import { appendFileSync, readFileSync } from 'node:fs';
import { classifyPath, guardTool } from './paths.mjs';
import { createTask } from './task.mjs';
import { getGoogleQuotaGate } from './rate-limit.mjs';

const policy = JSON.parse(readFileSync(new URL('./policy.json', import.meta.url), 'utf8'));
const provider = 'trp2';
const id = 'routed';
const priceKeys = ['input', 'output', 'cacheRead', 'cacheWrite'];

export function attach(pi, { emit, engine, scope = null, clock, nativeSummary, quotaGate = getGoogleQuotaGate(policy) } = {}) {
  let task;
  let lastResponseWasError = false;
  let quotaReservation;
  const onQuotaWait = data => emit({ type: 'quota_wait', id: task.status().id, policy: policy.version,
    at: (clock ?? Date.now)(), ...data });
  let pin = null;
  let lastStatus;
  let sensitiveSession = false;
  let canonicalScope;
  let lastPhysical;
  let handoffFailed = false;
  const compactions = new Set();
  const edits = new Map();
  const shellCalls = new Map();

  function ensureTask(cwd) {
    if (!task) {
      const targets = scope?.map(file => classifyPath(cwd, file, policy, true));
      canonicalScope = targets && new Set(targets.map(target => target.canonical));
      task = createTask({ policy, emit, engine, clock });
      if (sensitiveSession || targets?.some(target => target.sensitive)) task.sensitive();
    }
    return task;
  }

  async function availableModels(ctx) {
    const models = [];
    for (const [tier, entry] of policy.tiers.entries()) {
      const physical = ctx.modelRegistry.find(entry.provider, entry.model);
      if (!physical || !Number.isSafeInteger(physical.maxTokens) || physical.maxTokens <= 0 ||
          !priceKeys.every(key => Number.isFinite(physical.cost?.[key]) && physical.cost[key] >= 0) ||
          !(await ctx.modelRegistry.getApiKeyAndHeaders(physical)).apiKey) continue;
      models.push({ ...entry, tier, maxTokens: physical.maxTokens, cost: physical.cost, physical });
    }
    return models;
  }

  pi.registerVirtualModel({
    provider, id, name: 'TRP2 Routed', input: ['text'],
    async route(request, ctx) {
      if (handoffFailed) throw new Error('Native provider handoff failed; task stopped');
      if (request.reason === 'direct' || request.signal?.aborted) throw new Error('Route unavailable for this request');
      const models = await availableModels(ctx);
      request.signal?.throwIfAborted();
      ensureTask(ctx.cwd);
      for (const entry of ctx.sessionManager?.getBranch?.() ?? []) {
        if (entry.type === 'compaction') resetAfterCompaction(entry);
      }
      const selected = task.route({ models, messages: request.messages, reason: request.reason, pin });
      quotaReservation = await quotaGate.acquire({ provider: selected.provider, model: selected.model,
        messages: request.messages, signal: request.signal, onWait: onQuotaWait });
      request.signal?.throwIfAborted();
      lastPhysical = selected;
      return { model: selected.physical, thinkingLevel: selected.effort };
    }
  });

  pi.on('message_end', event => {
    if (event.message.role === 'assistant') {
      quotaReservation?.settle(event.message);
      quotaReservation = undefined;
      task?.settle(event.message);
      lastResponseWasError = event.message.stopReason === 'error';
    }
  });

  pi.on('tool_call', (event, ctx) => {
    const current = task;
    if (!current) return { block: true, reason: 'No authorized routed request' };
    const routed = ctx.model?.provider === provider && ctx.model?.id === id;
    if (event.toolName === 'bash') {
      shellCalls.set(event.toolCallId, event.input?.command ?? '');
      if (canonicalScope) return { block: true, reason: 'Shell execution is outside a file-scoped subtask' };
      if (!routed || current.status().tier < policy.shellMinimumTier) {
        current.requireReview();
        return { block: true, reason: 'Shell execution requires a review-tier call; the next request will step up' };
      }
      return;
    }
    const result = guardTool({ cwd: ctx.cwd, name: event.toolName, input: event.input,
      policy, tier: routed ? current.status().tier : null });
    if (result.sensitive) {
      sensitiveSession = true;
      current.sensitive();
    }
    if (result.block) return { block: true, reason: result.reason };
    if (canonicalScope && !canonicalScope.has(result.canonical)) {
      return { block: true, reason: 'Target outside written subtask scope' };
    }
    if (['edit', 'write'].includes(event.toolName)) edits.set(event.toolCallId, result.canonical);
  });

  pi.on('tool_execution_end', event => {
    const command = shellCalls.get(event.toolCallId);
    const exitCode = event.result?.structuredContent?.exit_code;
    const searchMiss = exitCode === 1 && typeof command === 'string' &&
      /^(?:rg|grep)\s/.test(command.trim()) && !/[;&|`$><\r\n]/.test(command);
    task?.outcome({ isError: event.isError && !searchMiss,
      edit: event.isError ? undefined : edits.get(event.toolCallId) });
    shellCalls.delete(event.toolCallId);
    edits.delete(event.toolCallId);
  });

  pi.on('user_bash', () => ({ result: { output: 'Shell execution disabled by TRP2',
    exitCode: 1, cancelled: false, truncated: false } }));
  pi.on('session_before_compact', () => ({ cancel: true }));
  function resetAfterCompaction(entry) {
    if (entry?.id && compactions.has(entry.id)) return;
    if (entry?.id) compactions.add(entry.id);
    quotaGate.resetEstimate();
    task?.compact();
  }
  pi.on('session_compact', event => resetAfterCompaction(event?.compactionEntry));
  pi.on('turn_end', async (event, ctx) => {
    if (!task || !lastPhysical || !event.toolResults?.length || event.outcome !== 'completed') return;
    const messages = event.context?.contextMessages;
    if (!messages) throw new Error('Pi turn boundary did not expose projected context');
    const models = await availableModels(ctx);
    const plan = task.preview({ models, messages: event.context.llmMessages ?? messages, pin });
    const target = models.find(model => model.tier === plan.selected?.tier);
    if (!target || (target.provider === lastPhysical.provider && target.model === lastPhysical.model)) return;
    const previous = lastPhysical;
    const summaryModel = policy.handoffSummaryUsesPreviousModel ? previous :
      models.find(model => model.tier === policy.handoffSummaryTier);
    if (!summaryModel) {
      handoffFailed = true;
      task.fail('native-provider-handoff-summary-failed');
      throw new Error('Configured handoff summary model unavailable');
    }
    const summarize = nativeSummary ?? (await import('/opt/pi/node_modules/@earendil-works/pi-coding-agent/dist/core/compaction/compaction.js')).generateSummaryWithUsage;
    const { apiKey, headers } = await ctx.modelRegistry.getApiKeyAndHeaders(summaryModel.physical);
    const deadline = AbortSignal.timeout(policy.summaryTimeoutMs);
    let cap = Math.min(summaryModel.maxTokens, policy.summaryMaxTokens);
    const retryCap = Math.min(summaryModel.maxTokens, policy.summaryRetryMaxTokens);
    let retryableLength = false;
    const meteredStream = async (physical, context, options = {}) => {
      if (context.tools?.length) throw new Error('A handoff summary must have no tools');
      const signal = options.signal ? AbortSignal.any([options.signal, deadline]) : deadline;
      signal.throwIfAborted();
      const pricingMessages = context.systemPrompt ? [{ role: 'system', content: context.systemPrompt }, ...context.messages] : context.messages;
      task.route({ models: [{ ...summaryModel, maxTokens: cap }], comparisonModels: models.map(model => ({ ...model, maxTokens: Math.min(model.maxTokens, cap) })), messages: pricingMessages, pin: summaryModel.tier,
        purpose: 'handoff-summary', reason: 'native-provider-handoff-summary' });
      const reservation = await quotaGate.acquire({ provider: summaryModel.provider, model: summaryModel.model,
        messages: pricingMessages, signal, onWait: onQuotaWait });
      signal.throwIfAborted();
      const stream = await ctx.modelRegistry.streamSimple(physical, context, { ...options, reasoning: summaryModel.effort, maxTokens: cap, signal });
      const response = await stream.result();
      reservation.settle(response);
      task.settle({ ...response, thinkingLevel: response.thinkingLevel ?? summaryModel.effort });
      // Match task.settle's measured-usage requirements before allowing a retry.
      retryableLength = !signal.aborted && response.stopReason === 'length' &&
        response.provider === summaryModel.provider && response.model === summaryModel.model &&
        [...priceKeys, 'totalTokens'].every(key => Number.isFinite(response.usage?.[key]) && response.usage[key] >= 0) &&
        Number.isFinite(response.usage?.cost?.total) && response.usage.cost.total >= 0;
      signal.throwIfAborted();
      return { result: async () => response };
    };
    let summary;
    try {
      for (let attempt = 0; attempt < policy.summaryMaxAttempts; attempt++) {
        retryableLength = false;
        deadline.throwIfAborted();
        try {
          summary = await summarize(messages, summaryModel.physical, 0, apiKey, headers,
            deadline, 'Preserve the original objective, exact file paths, changes already made, tool and test results, and all unfinished work. Continue the original task; do not report completion until verified.',
            undefined, summaryModel.effort, meteredStream, undefined, { enabled: false });
          deadline.throwIfAborted();
          break;
        } catch (error) {
          if (!retryableLength || deadline.aborted || attempt + 1 >= policy.summaryMaxAttempts || retryCap <= cap) throw error;
          cap = retryCap;
        }
      }
    } catch (error) {
      handoffFailed = true;
      task.fail('native-provider-handoff-summary-failed');
      throw error;
    }
    return { entries: [...event.entries, { type: 'compaction', summary: summary.text,
      firstKeptEntryId: null, usage: summary.usage, details: { trp2: 'provider-handoff',
        from: previous.provider + '/' + previous.model, to: target.provider + '/' + target.model } }], continue: true };
  });
  pi.on('input', () => {
    if (task && lastResponseWasError) { task.finish(); task = undefined; lastPhysical = undefined; lastResponseWasError = false; }
  });
  pi.on('agent_end', () => {
    if (policy.workRetries > 0 && lastResponseWasError && !handoffFailed) return;
    lastStatus = task?.status() ?? lastStatus;
    task?.finish();
    task = undefined;
    quotaReservation = undefined;
    quotaGate.resetEstimate();
    lastPhysical = undefined;
    handoffFailed = false;
    lastResponseWasError = false;
    edits.clear();
    shellCalls.clear();
  });
  pi.on('session_shutdown', () => task?.finish());

  pi.registerCommand('route', {
    description: 'Show routing or set /route auto or /route off [economy|review]',
    handler(args, ctx) {
      const [mode, tier, extra] = args.trim().split(/\s+/);
      if (!extra && mode === 'auto' && !tier) pin = null;
      else if (!extra && mode === 'off' && (!tier || policy.tiers.some(entry => entry.name === tier))) {
        pin = tier ? policy.tiers.findIndex(entry => entry.name === tier) : task?.status().tier ?? lastStatus?.tier ?? 0;
      } else if (mode) {
        ctx.ui.notify('Usage: /route [auto|off [economy|review]]', 'warning');
        return;
      }
      const status = task?.status() ?? lastStatus;
      ctx.ui.notify('TRP2 ' + (pin === null ? 'auto' : 'pinned ' + policy.tiers[pin].name) +
        (status ? ' | ' + status.lastDecision + ' | ' + (status.latest?.policyRule ?? 'blocked') + ' | ' + (status.latest?.advice?.reason ?? '') + ' | accounted $' + status.spentUsd.toFixed(4) : ''), 'info');
    }
  });

}

export default function extension(pi) {
  const trace = process.env.TRP2_TRACE ?? '/tmp/trp2-receipts.jsonl';
  attach(pi, {
    emit: event => appendFileSync(trace, JSON.stringify({ ...event, configuration: 'Best' }) + '\n', { mode: 0o600 }),
    engine: process.env.TRP2_ENGINE ?? 'cache-aware',
    scope: process.env.TRP2_SCOPE ? JSON.parse(process.env.TRP2_SCOPE) : null
  });
}
