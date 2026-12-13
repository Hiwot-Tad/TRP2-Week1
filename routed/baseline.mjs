// Observe pinned baselines without selecting or rewriting their model or context.
import { appendFileSync, readFileSync } from 'node:fs';
import { createTask } from './task.mjs';
import { getGoogleQuotaGate } from './rate-limit.mjs';
const policy = JSON.parse(readFileSync(new URL('./policy.json', import.meta.url), 'utf8'));
export default function baseline(pi, { quotaGate = getGoogleQuotaGate(policy), clock } = {}) {
  const configuration = process.env.TRP2_CONFIGURATION;
  if (!['A', 'B'].includes(configuration)) throw new Error('Baseline requires A or B');
  const entry = policy.tiers[configuration === 'A' ? policy.tiers.length - 1 : 0];
  let task;
  let lastResponseWasError = false;
  let quotaReservation;
  const trace = process.env.TRP2_TRACE;
  if (!trace) throw new Error('Baseline trace path missing');
  const emit = event => appendFileSync(trace, JSON.stringify({ ...event, configuration, observer: 'pinned-baseline' }) + '\n', { mode: 0o600 });
  pi.on('context', async (event, ctx) => {
    const physical = ctx.modelRegistry.find(entry.provider, entry.model);
    if (!physical || ctx.model?.provider !== entry.provider || ctx.model?.id !== entry.model) throw new Error('Baseline physical model does not match configuration');
    const model = { ...entry, tier: 0, effort: ctx.thinkingLevel, maxTokens: physical.maxTokens, cost: physical.cost };
    if (!task) task = createTask({ policy: { ...policy, version: 'baseline-' + configuration,
      tiers: [entry], handoffSummaryUsesPreviousModel: false }, emit, clock, engine: 'threshold' });
    task.route({ models: [model], messages: event.messages, pin: 0, reason: 'pinned-' + configuration });
    quotaReservation = await quotaGate.acquire({ provider: entry.provider, model: entry.model,
      messages: event.messages, signal: event.signal,
      onWait: data => emit({ type: 'quota_wait', id: task.status().id, policy: 'baseline-' + configuration,
        at: (clock ?? Date.now)(), ...data }) });
    event.signal?.throwIfAborted();
    // Observation only: returning undefined preserves Pi's messages.
  });
  pi.on('message_end', event => {
    if (event.message.role === 'assistant') {
      quotaReservation?.settle(event.message);
      quotaReservation = undefined;
      task?.settle(event.message);
      lastResponseWasError = event.message.stopReason === 'error';
    }
  });
  pi.on('input', () => { if (task && lastResponseWasError) { task.finish(); task = undefined; lastResponseWasError = false; } });
  pi.on('agent_end', () => { if (policy.workRetries > 0 && lastResponseWasError) return; task?.finish(); task = undefined; quotaReservation = undefined; quotaGate.resetEstimate(); });
  pi.on('session_shutdown', () => task?.finish());
}
