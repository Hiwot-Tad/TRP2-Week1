// Offline synthetic protocol probe for Pi 1.10.0. No keys or provider inference.
// Mount this file read-only into a network-disabled container; see final report.
// Tests native turn_end boundary drafts, NOT ctx.compact() or live Gemini compatibility.
import assert from 'node:assert/strict';
import { mkdtempSync, readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';

assert.equal(process.platform, 'linux', 'Run only in the authorized offline Docker image');
globalThis.fetch = async () => { throw new Error('Probe forbids network'); };
const root = '/opt/pi/node_modules/@earendil-works/pi-coding-agent';
assert.equal(JSON.parse(readFileSync(root + '/package.json')).version, '1.10.0');
const { createAgentSession, DefaultResourceLoader, ModelRuntime, SessionManager,
  SettingsManager, generateSummaryWithUsage } = await import(root + '/dist/index.js');
const cwd = mkdtempSync(path.join(tmpdir(), 'trp2-boundary-probe-'));
const records = [];
const log = (type, data = {}) => {
  const event = { type, synthetic: true, ...data };
  records.push(event);
  process.stdout.write(JSON.stringify(event) + '\n');
};
const credentials = {
  read: async () => undefined, list: async () => [],
  modify: async () => { throw new Error('No credential writes'); },
  delete: async () => { throw new Error('No credential writes'); }
};
const runtime = await ModelRuntime.create({
  credentials, modelsPath: null, allowModelNetwork: false, refreshOnCreate: false
});
const first = runtime.getModels('openrouter').find(model => model.input?.includes('text'));
const second = runtime.getModels('google').find(model => model.input?.includes('text'));
assert.ok(first && second, 'Requires installed OpenRouter and Google chat catalogs');
// Test-only availability stand-in; no credential is supplied or resolved.
// Pi still runs its real virtual router and physical-catalog validation.
// Both the agent stream and helper stream below use synthetic transport exclusively.
const configured = runtime.hasConfiguredAuth.bind(runtime);
runtime.hasConfiguredAuth = provider =>
  provider === first.provider || provider === second.provider || configured(provider);
runtime.getAuth = async () => undefined;
const virtualProvider = 'boundary-probe';
const summaryText = 'NATIVE_BOUNDARY_SUMMARY: synthetic tool completed; preserve PENDING_DRAFT_MARKER and finish the objective.';
const oldCallId = 'OLD_FOREIGN_TOOL_CALL';
const pendingText = 'PENDING_DRAFT_MARKER: preserve the synthetic unfinished objective.';
let routeCount = 0;
let assistantCalls = 0;
let summaryCalls = 0;
let toolExecutions = 0;
let turnEnds = 0;
let messageEnds = 0;
let agentStarts = 0;
let agentEnds = 0;
let settled = 0;
let compactEvents = 0;
let compactEntries = 0;
let cacheResets = 0;
let extensionEntryEvents = 0;
const seenCompactions = new Set();
function observeCompactions(ctx) {
  for (const entry of ctx.sessionManager.getBranch()) {
    if (entry.type !== 'compaction' || seenCompactions.has(entry.id)) continue;
    cacheResets++; // Stand-in for task.compact(); no provider/cache behavior simulated.
    seenCompactions.add(entry.id);
    log('cache_reset', { source: 'virtual route ctx.sessionManager.getBranch', compactionId: entry.id, observedLiveCache: false });
  }
}
let boundaryCommitted = false;
let session;
const errors = [];
const tokenUsage = () => ({
  input: 100, output: 12, cacheRead: 0, cacheWrite: 0, totalTokens: 112,
  cost: { input: 0.001, output: 0.002, cacheRead: 0, cacheWrite: 0,
    total: 0.003, totalFromProvider: false }
});
const hasTools = messages => messages.some(message =>
  message.role === 'toolResult' || (Array.isArray(message.content) &&
    message.content.some(block => block.type === 'toolCall')));
const includes = (value, text) => JSON.stringify(value).includes(text);
const virtualDefinition = {
  provider: virtualProvider, id: 'routed', name: 'Boundary offline router', input: ['text'],
  route: async (request, ctx) => {
    assert.ok(ctx?.sessionManager, 'Must route through actual extension context');
    observeCompactions(ctx);
    const resetCount = cacheResets;
    observeCompactions(ctx);
    assert.equal(cacheResets, resetCount, 'Repeated branch observation must not duplicate resets');
    routeCount++;
    const model = routeCount === 1 ? first : second;
    assert.equal(cacheResets, routeCount === 1 ? 0 : 1, 'Reset must happen before second route dispatch');
    if (routeCount === 2) {
      assert.equal(boundaryCommitted, true, 'Compaction must commit before routing next request');
      assert.equal(hasTools(request.messages), false, 'Router must not see old tool structures');
      assert.equal(includes(request.messages, oldCallId), false);
      assert.equal(includes(request.messages, summaryText), true);
      log('next_route_context_verified', {
        oldToolCalls: 0, oldToolResults: 0, nativeSummaryPresent: true,
        messageRoles: request.messages.map(message => message.role)
      });
    }
    assert.ok(routeCount <= 2, 'Unexpected routing loop');
    log('route', { index: routeCount, reason: request.reason, provider: model.provider, model: model.id });
    return { model, thinkingLevel: 'off' };
  }
};
// Pre-register only to give SDK construction an explicit virtual selection.
// Extension binding replaces this sentinel with the real contextual router.
runtime.registerVirtualModel({ ...virtualDefinition, route: () => { throw new Error('Extension router was not bound'); } });
const settingsManager = SettingsManager.inMemory({
  compaction: { enabled: false, keepRecentTokens: 0 },
  retry: { enabled: false, provider: { maxRetries: 0 } },
  cacheWarming: 'off', enableAnalytics: false
});
const sessionManager = SessionManager.inMemory(cwd);
const makeMessage = (model, content, stopReason = 'stop') => ({
  role: 'assistant', provider: model.provider, model: model.id, api: model.api,
  thinkingLevel: 'off', content, stopReason, usage: tokenUsage(), timestamp: Date.now()
});
// Pi's normal agent loop needs an async iterable plus result(); the helper consumes result().
const streamOf = message => ({
  async *[Symbol.asyncIterator]() { yield { type: 'done', reason: message.stopReason, message }; },
  result: async () => message
});
const summaryTransport = async (model, context, options) => {
  summaryCalls++;
  assert.equal(model.provider, first.provider);
  assert.equal(model.id, first.id);
  assert.equal(options.cacheRetention, 'none');
  assert.ok(includes(context.messages, 'synthetic_echo') && includes(context.messages, 'Synthetic tool result: finished.'), 'Real helper must serialize the completed tool history');
  assert.ok(includes(context.messages, pendingText), 'Real helper must serialize preceding handler drafts');
  const response = makeMessage(model, [{ type: 'text', text: summaryText }]);
  log('summary_usage', { provider: model.provider, model: model.id,
    usage: response.usage, source: 'synthetic summary stream result', actualProviderSpend: null });
  return streamOf(response);
};
const loader = new DefaultResourceLoader({
  cwd, agentDir: cwd, settingsManager, noExtensions: true, noSkills: true,
  noPromptTemplates: true, noThemes: true, noContextFiles: true,
  extensionFactories: [pi => {
    pi.registerVirtualModel(virtualDefinition);
    pi.on('entry_appended', () => { extensionEntryEvents++; }); // Deliberately unsupported: must never fire.
    // First handler adds a pending draft. Pi rebuilds the preview before the next handler.
    pi.on('turn_end', event => {
      if (turnEnds !== 0) return;
      return { entries: [...event.entries, {
        type: 'custom_message', customType: 'pending-probe',
        content: pendingText, display: false
      }] };
    });
    pi.on('turn_end', async event => {
      turnEnds++;
      if (turnEnds !== 1) return;
      assert.equal(event.toolResults.length, 1);
      assert.equal(toolExecutions, 1);
      assert.equal(event.entries.length, 1);
      assert.equal(includes(sessionManager.buildSessionProjection().messages, pendingText), false,
        'Draft must not be committed yet');
      const messages = event.context.contextMessages;
      assert.equal(hasTools(messages), true);
      assert.equal(includes(messages, oldCallId), true);
      assert.equal(includes(messages, pendingText), true);
      log('boundary_preview_verified', {
        completedToolResultPresent: true, pendingDraftIncluded: true,
        pendingDraftNotYetCommitted: true, pendingEntries: event.entries.length
      });
      // Exact installed helper signature:
      // (messages, model, reserveTokens, apiKey, headers, signal, customInstructions,
      //  previousSummary, thinkingLevel, streamFn, env, retry, callbacks, sessionId)
      const result = await generateSummaryWithUsage(
        messages, first, undefined, undefined, undefined, new AbortController().signal,
        'Preserve the objective, completed tools and unfinished work.',
        undefined, 'off', summaryTransport, undefined,
        settingsManager.getRetrySettings(), undefined, undefined
      );
      assert.equal(result.text, summaryText);
      assert.deepEqual(result.usage, tokenUsage());
      log('boundary_compaction_returned', { firstKeptEntryId: null, continue: true });
      return { entries: [...event.entries, {
        type: 'compaction', summary: result.text, firstKeptEntryId: null,
        usage: result.usage, details: { synthetic: true, purpose: 'provider-handoff-probe' }
      }], continue: true };
    });
    pi.on('session_compact', () => { compactEvents++; });
    pi.on('message_end', event => {
      if (event.message.role === 'assistant') messageEnds++;
    });
    pi.on('agent_start', () => { agentStarts++; });
    pi.on('agent_end', () => { agentEnds++; });
    pi.on('agent_settled', event => {
      settled++; assert.equal(event.aborted, false);
    });
  }]
});
const timeout = setTimeout(() => {
  log('probe_fail', { reason: '15-second offline timeout' });
  process.exit(1);
}, 15000);
timeout.unref();
try {
  await loader.reload();
  ({ session } = await createAgentSession({
    cwd, agentDir: cwd, modelRuntime: runtime,
    model: runtime.getModel(virtualProvider, 'routed'), thinkingLevel: 'off',
    tools: ['synthetic_echo'], resourceLoader: loader, settingsManager, sessionManager,
    customTools: [{
      name: 'synthetic_echo', label: 'Synthetic echo', description: 'Offline no-op tool',
      parameters: { type: 'object', properties: {}, additionalProperties: false },
      execute: async () => {
        toolExecutions++;
        return { content: [{ type: 'text', text: 'Synthetic tool result: finished.' }], details: { synthetic: true } };
      }
    }]
  }));
  session.subscribe(event => {
    if (event.type !== 'entry_appended') return;
    log('entry_appended', { entryType: event.entry.type, id: event.entry.id });
    if (event.entry.type === 'compaction') {
      compactEntries++;
      assert.equal(event.entry.firstKeptEntryId, event.entry.id); // Pi persists null as self-retention.
      assert.deepEqual(event.entry.usage, tokenUsage());
      const projected = sessionManager.buildSessionProjection().messages;
      assert.equal(hasTools(projected), false);
      assert.ok(projected.some(message => message.role === 'compactionSummary' && message.summary === summaryText));
      boundaryCommitted = true;

    }
  });
  // Replace transport before any prompt. Native SDK preparation, virtual routing,
  // tool execution, boundary commit and continuation remain intact.
  session.agent.streamFunction = async (model, context) => {
    assistantCalls++;
    assert.ok(assistantCalls <= 2, 'Unexpected provider call');
    if (assistantCalls === 1) {
      assert.equal(model.provider, first.provider);
      return streamOf(makeMessage(model, [{
        type: 'toolCall', id: oldCallId, name: 'synthetic_echo', arguments: {}
      }], 'toolUse'));
    }
    assert.equal(model.provider, second.provider);
    assert.equal(hasTools(context.messages), false);
    assert.equal(includes(context.messages, oldCallId), false);
    assert.equal(includes(context.messages, summaryText), true);
    log('continuation_transport_verified', {
      provider: model.provider, model: model.id,
      oldToolCalls: 0, oldToolResults: 0, nativeSummaryPresent: true
    });
    return streamOf(makeMessage(model, [{ type: 'text', text: 'Synthetic objective completed after native handoff.' }]));
  };
  await session.bindExtensions({
    onError: event => { errors.push(event); log('extension_error', { message: event.error ?? event.message }); }
  });
  await session.prompt('Run synthetic_echo, then complete this synthetic objective.');
  assert.deepEqual(errors, []);
  assert.equal(routeCount, 2); assert.equal(assistantCalls, 2);
  assert.equal(summaryCalls, 1); assert.equal(toolExecutions, 1);
  assert.equal(turnEnds, 2); assert.equal(messageEnds, 2, 'Summary must not emit normal assistant message_end');
  assert.equal(compactEntries, 1); assert.equal(compactEvents, 0); assert.equal(cacheResets, 1); assert.equal(extensionEntryEvents, 0);
  assert.equal(agentStarts, 1); assert.equal(agentEnds, 1); assert.equal(settled, 1);
  log('probe_pass', {
    sdkVersion: '1.10.0', routes: routeCount, assistantCalls, summaryCalls, toolExecutions,
    turnEnds, assistantMessageEnds: messageEnds, agentStarts, agentEnds, settled,
    compactionEntryAppended: compactEntries, sessionCompactEvents: compactEvents,
    cacheResets, extensionEntryEvents, resetFromRouteBranch: true, deduplicatedBranchObservation: true, normalContinuation: true, noOldToolHistoryInNextRequest: true,
    nativeCompactionSummaryPresent: true,
    limitation: 'Synthetic transport and availability only; no live Gemini/signature compatibility or cache behavior demonstrated.'
  });
} catch (error) {
  log('probe_fail', { message: error.message, stack: error.stack });
  process.exitCode = 1;
} finally {
  clearTimeout(timeout);
  session?.dispose();
}
