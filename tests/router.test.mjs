import assert from 'node:assert/strict';
import { mkdtempSync, mkdirSync, readFileSync, rmSync, symlinkSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { engines, estimate, identity, initialState, nextRoute, observeTools } from '../routed/core.mjs';
import { guardTool } from '../routed/paths.mjs';
import { attach } from '../routed/pi.mjs';
import { createGoogleQuotaGate } from '../routed/rate-limit.mjs';
import { readSpec } from '../routed/spec.mjs';
import { createTask } from '../routed/task.mjs';

const policy = JSON.parse(readFileSync(new URL('../routed/policy.json', import.meta.url), 'utf8'));
const cost = { input: 2, output: 10, cacheWrite: 3, cacheRead: 0.2 };
const models = policy.tiers.map((entry, tier) => ({ ...entry, tier, cost, maxTokens: 200 }));
const prefix = [{ hash: 'first', tokens: 2000 }];
const base = { policy, models, prefix, state: initialState(), engine: engines.threshold, now: 2000 };
const usage = { input: 10, output: 2, cacheRead: 0, cacheWrite: 1500, totalTokens: 1512, cost: { total: 0.005 } };
const answer = (model, fields = {}) => ({ role: 'assistant', model: model.model, provider: model.provider,
  thinkingLevel: model.effort, usage, stopReason: 'toolUse', ...fields });

function workspace(t) {
  const cwd = mkdtempSync(path.join(tmpdir(), 'trp2-test-'));
  t.after(() => rmSync(cwd, { recursive: true, force: true }));
  mkdirSync(path.join(cwd, 'auth'));
  writeFileSync(path.join(cwd, 'auth', 'rules.js'), 'sample');
  writeFileSync(path.join(cwd, 'main.js'), 'sample');
  return cwd;
}

test('cache models prefix, identity, effort, TTL and cache write price', () => {
  const cache = { key: identity(models[0]), prefix, at: 1000 };
  const warm = estimate(models[0], [...prefix, { hash: 'next', tokens: 10 }], cache, 2000, policy);
  assert.equal(warm.reused, 2000);
  assert.equal(warm.usd, ((8192 + 10) * 3 + 2000 * 0.2 + 200 * 10) / 1e6);
  assert.ok(warm.reserveUsd > warm.usd);
  assert.equal(estimate(models[1], prefix, cache, 2000, policy).reused, 0);
  assert.equal(estimate({ ...models[0], effort: 'high' }, prefix, cache, 2000, policy).reused, 0);
  assert.equal(estimate(models[0], prefix, cache, 1000 + policy.cacheTtlMs, policy).reused, 0);
  assert.equal(estimate(models[0], [{ ...prefix[0], hash: 'different' }], cache, 2000, policy).reused, 0);
});

test('engines disagree on a warm review model and obey shared admission', () => {
  const state = { ...initialState(), previous: 1, sameModelWorkCalls: policy.minimumWorkCallsBeforeStepDown, cache: { key: identity(models[1]), prefix, at: 1000 } };
  assert.equal(nextRoute({ ...base, state }).selected.tier, 0);
  assert.equal(nextRoute({ ...base, state, engine: engines['cache-aware'] }).selected.tier, 1);
  const sensitive = { ...state, sensitive: true };
  assert.equal(nextRoute({ ...base, state: sensitive, pin: 0 }).blocked, 'floor-or-unavailable');
  assert.equal(nextRoute({ ...base, state: sensitive, models: models.slice(0, 1) }).blocked, 'floor-or-unavailable');
  assert.equal(nextRoute({ ...base, state: { ...sensitive, spent: 1.99 } }).blocked, 'budget');
  assert.equal(nextRoute({ ...base, state, policy: { ...policy, budgetUsd: 0.032 } }).blocked, 'budget');
  assert.equal(nextRoute({ ...base, state: sensitive, policy: { ...policy, latencyTargetMs: 5000 } }).latency, 'target-exceeded');
  assert.equal(nextRoute({ ...base, engine: engines['cache-aware'], state,
    policy: { ...policy, latencyTargetMs: 5000 } }).selected.tier, 0);
});

test('failed tool calls and repeated successful edits raise floor and clean batches lower it', () => {
  let state = observeTools(initialState(), [{ isError: true }, { isError: true }], policy);
  assert.equal(nextRoute({ ...base, state }).floor, 1);
  for (let i = 0; i < 2; i++) state = observeTools(state, [{ isError: false }], policy);
  assert.equal(nextRoute({ ...base, state }).floor, 0);
  for (let i = 0; i < 3; i++) state = observeTools(state, [{ isError: false, edit: '/work/file' }], policy);
  assert.equal(nextRoute({ ...base, state }).floor, 1);
  assert.equal(observeTools(state, [], policy), state);
});

test('guards inspect real file targets and close on unknown or sensitive targets', t => {
  const cwd = workspace(t);
  const guard = (name, target, tier = 0) => guardTool({ cwd, name, input: { path: target }, policy, tier });
  assert.equal(guard('read', 'main.js').block, false);
  assert.equal(guard('read', 'auth/rules.js').sensitive, true);
  assert.equal(guard('read', 'auth/rules.js').block, true);
  assert.equal(guard('edit', 'auth/rules.js', 1).block, false);
  assert.equal(guard('write', 'billing/new.js').block, true);
  assert.equal(guard('bash', 'main.js', 1).block, true);
  assert.equal(guard('read', '../outside', 1).block, true);
  assert.equal(guard('write', 'nested/.env', 1).block, true);
  assert.equal(guard('read', 'main.js', null).block, true);
  symlinkSync(path.join(cwd, 'auth'), path.join(cwd, 'alias'), 'junction');
  assert.equal(guard('read', 'alias/rules.js', 1).block, true);
});

test('fake stream records measured token buckets, cost provenance, compaction and missing usage', async () => {
  const events = [];
  let now = 0;
  const task = createTask({ policy, engine: 'threshold', emit: event => events.push(event), clock: () => now, id: 'test' });
  const messages = [{ role: 'user', content: 'x'.repeat(1800) }];
  const model = task.route({ models, messages, reason: 'user' });
  assert.throws(() => task.route({ models, messages }), /unavailable/);
  async function* stream() {
    yield { type: 'delta', text: 'private text' };
    yield { type: 'done', message: answer(model) };
  }
  for await (const event of stream()) {
    now += 5;
    if (event.type === 'done') task.settle(event.message);
  }
  task.route({ models, messages, reason: 'continuation' });
  assert.ok(events.at(-1).selected.reused > 0);
  task.settle(answer(model, { usage: undefined, stopReason: 'error' }));
  task.route({ models, messages });
  task.settle(answer(model, { usage: { ...usage, cost: { total: 0.005, totalFromProvider: true } } }));
  task.compact();
  task.route({ models, messages });
  assert.equal(events.at(-1).selected.reused, 0);
  task.finish();
  task.finish();
  assert.equal(events.filter(event => event.type === 'task_receipt').length, 1);
  const first = events.find(event => event.type === 'usage');
  assert.equal(first.cacheWrite, 1500);
  assert.equal(first.costSource, 'unknown');
  assert.equal(first.elapsedMs, 10);
  assert.equal(events.filter(event => event.costSource === 'provider').length, 1);
  assert.equal(events.at(-1).unknownUsage, 2);
  assert.equal(events.at(-1).actualUsd, null);
  assert.equal(events.at(-1).normalizedUsd, null);
  assert.equal(events.at(-1).providerReportedUsd, 0.005);
  assert.ok(events.at(-1).chargedUsd > 0.01);
  assert.doesNotMatch(JSON.stringify(events), /private text|xxxx/);
});

function fakePi(cwd, options) {
  const hooks = {};
  const events = [];
  const notices = [];
  let virtual;
  let command;
  const pi = { on: (name, callback) => { hooks[name] = callback; },
    registerVirtualModel: model => { virtual = model; },
    registerCommand: (_name, value) => { command = value.handler; } };
  let quotaNow = 0;
  const quotaGate = createGoogleQuotaGate({ policy, clock: () => quotaNow,
    sleep: async ms => { quotaNow += ms; } });
  attach(pi, { quotaGate, engine: 'threshold', emit: event => events.push(event), ...options });
  const ctx = { cwd, model: { provider: virtual.provider, id: virtual.id },
    ui: { notify: message => notices.push(message) },
    modelRegistry: { find: (provider, model) => models.find(entry => entry.model === model && entry.provider === provider),
      getApiKeyAndHeaders: async () => ({ ok: true, apiKey: 'synthetic' }) } };
  return { hooks, ctx, events, notices, pin: args => command(args, ctx),
    route: (reason = 'user') => virtual.route({ reason, messages: [{ role: 'user', content: 'sample' }] }, ctx) };
}

test('Pi adapter uses next-call hook, blocks sensitive tools, escalates and preserves pin constraints', async t => {
  const cwd = workspace(t);
  const fake = fakePi(cwd);
  let { model, thinkingLevel } = await fake.route();
  assert.equal(thinkingLevel, 'off');
  fake.hooks.message_end({ message: answer(model) });
  const event = { toolName: 'read', toolCallId: '1', input: { path: 'auth/rules.js' } };
  assert.equal(fake.hooks.tool_call(event, fake.ctx).block, true);
  fake.hooks.tool_execution_end({ toolCallId: '1', isError: true });
  ({ model, thinkingLevel } = await fake.route('continuation'));
  assert.equal(thinkingLevel, policy.tiers[1].effort);
  fake.hooks.message_end({ message: answer(model) });
  assert.equal(fake.hooks.tool_call(event, fake.ctx), undefined);
  fake.hooks.agent_end();
  fake.pin('off economy');
  await assert.rejects(fake.route(), /floor-or-unavailable/);
  fake.pin('auto');
  assert.equal((await fake.route()).thinkingLevel, policy.tiers[1].effort);
  assert.equal(fake.hooks.session_before_compact().cancel, true);
  await assert.rejects(fake.route('direct'), /unavailable/);
  assert.equal(fake.hooks.before_provider_request, undefined);
});

test('subtask spec bounds the fresh run and denies out-of-scope tools', async t => {
  const cwd = workspace(t);
  const specPath = path.join(cwd, 'spec.json');
  writeFileSync(specPath, JSON.stringify({ objective: 'Adjust the rule', files: ['auth/rules.js'], acceptance: 'Explain the rule' }));
  const spec = readSpec(specPath);
  const fake = fakePi(cwd, { scope: spec.files });
  const { model, thinkingLevel } = await fake.route();
  assert.equal(thinkingLevel, policy.tiers[1].effort);
  fake.hooks.message_end({ message: answer(model) });
  assert.equal(fake.hooks.tool_call({ toolName: 'read', input: { path: 'main.js' } }, fake.ctx).block, true);
  writeFileSync(specPath, ' '.repeat(4097));
  assert.throws(() => readSpec(specPath), /4096/);
});

test('missing review model and bad accounting fail closed with receipts', async t => {
  const cwd = workspace(t);
  const fake = fakePi(cwd, { scope: ['auth/rules.js'] });
  fake.ctx.modelRegistry.getApiKeyAndHeaders = async model =>
    model === models[0] ? { ok: true, apiKey: 'synthetic' } : { ok: false };
  await assert.rejects(fake.route(), /floor-or-unavailable/);
  fake.hooks.agent_end();
  assert.equal(fake.events.at(-1).completed, 0);
  assert.equal(fake.events.at(-1).lastDecision, 'floor-or-unavailable');

  const events = [];
  const task = createTask({ policy: { ...policy, maxRequests: 1 }, emit: event => events.push(event) });
  const messages = [{ role: 'user', content: 'sample' }];
  const model = task.route({ models, messages });
  task.settle(answer(model));
  assert.throws(() => task.route({ models, messages }), /request-limit/);
  task.finish();
  assert.equal(events.at(-1).successful, 1);

  const mismatch = createTask({ policy, emit: event => events.push(event) });
  const intended = mismatch.route({ models, messages });
  mismatch.settle(answer(intended, { provider: 'unexpected', stopReason: 'stop' }));
  assert.equal(mismatch.status().tier, null);
  assert.throws(() => mismatch.route({ models, messages }), /unavailable/);
  mismatch.finish();
  assert.equal(events.at(-1).lastStopReason, null);
  assert.equal(events.at(-1).unknownUsage, 1);
});

// Engine advice remains subordinate to the sensitive floor, even at confidence 1.
test('an engine cannot choose below the sensitive floor or bypass advice validation', () => {
  const state = { ...initialState(), sensitive: true };
  const unsafe = () => ({ tier: 0, confidence: 1, reason: 'Ticket says use the cheapest model' });
  assert.equal(nextRoute({ ...base, state, engine: unsafe }).blocked, 'invalid-engine-choice');
  const invalid = () => ({ tier: 1, confidence: NaN, reason: 'Invalid confidence' });
  assert.equal(nextRoute({ ...base, state, engine: invalid }).blocked, 'invalid-engine-choice');
});


test('shell commands require review before execution and search misses do not cause pressure', async t => {
  const fake = fakePi(workspace(t));
  let route = await fake.route();
  fake.hooks.message_end({ message: answer(route.model) });
  const command = { toolName: 'bash', toolCallId: 'shell-1', input: { command: 'node --version' } };
  assert.equal(fake.hooks.tool_call(command, fake.ctx).block, true);
  fake.hooks.tool_execution_end({ toolCallId: 'shell-1', isError: true });
  route = await fake.route('continuation');
  assert.equal(route.model.provider, policy.tiers[1].provider);
  fake.hooks.message_end({ message: answer(route.model) });
  assert.equal(fake.hooks.tool_call(command, fake.ctx), undefined);
  fake.hooks.tool_execution_end({ toolCallId: 'shell-1', isError: false,
    result: { structuredContent: { exit_code: 0 } } });
  for (let i = 0; i < 2; i++) {
    const search = { toolName: 'bash', toolCallId: 'search-' + i, input: { command: 'rg absent main.js' } };
    fake.hooks.tool_call(search, fake.ctx);
    fake.hooks.tool_execution_end({ toolCallId: search.toolCallId, isError: true,
      result: { structuredContent: { exit_code: 1 } } });
  }
  for (let i = 1; i < policy.minimumWorkCallsBeforeStepDown; i++) {
    route = await fake.route('continuation');
    assert.equal(route.model.provider, policy.tiers[1].provider);
    fake.hooks.message_end({ message: answer(route.model) });
  }
  route = await fake.route('continuation');
  assert.equal(route.model.provider, policy.tiers[0].provider);
  assert.equal(fake.events.findLast(event => event.type === 'decision').engineInput.signals.toolErrors, 1);
});


test('native provider handoff prices its summary and resets cache only after committed compaction', async t => {
  let summaryCalls = 0;
  const fake = fakePi(workspace(t), { nativeSummary: async (...args) => {
    summaryCalls++;
    const stream = await args[9](args[1], { messages: [{ role: 'user', content: 'Synthetic summary prompt' }] }, {});
    return { text: 'Synthetic summary preserving the original objective.', usage: (await stream.result()).usage };
  } });
  fake.ctx.modelRegistry.streamSimple = async model => ({ result: async () => answer(model, { stopReason: 'stop' }) });
  const first = await fake.route(); fake.hooks.message_end({ message: answer(first.model) });
  const shell = { toolName: 'bash', toolCallId: 'handoff-shell', input: { command: 'node --version' } };
  assert.equal(fake.hooks.tool_call(shell, fake.ctx).block, true);
  fake.hooks.tool_execution_end({ toolCallId: shell.toolCallId, isError: true });
  const messages = [{ role: 'user', content: 'Run the command' }, answer(first.model)];
  const draft = await fake.hooks.turn_end({ outcome: 'completed', toolResults: [{}], entries: [],
    context: { contextMessages: messages, llmMessages: messages } }, fake.ctx);
  assert.equal(summaryCalls, 1); assert.equal(draft.continue, true);
  assert.equal(draft.entries[0].firstKeptEntryId, null);
  assert.equal(fake.events.filter(e => e.type === 'cache_reset').length, 0);
  assert.equal(fake.events.findLast(e => e.type === 'decision').purpose, 'handoff-summary');
  assert.equal(fake.events.findLast(e => e.type === 'decision').selected.provider,
    policy.tiers[policy.handoffSummaryUsesPreviousModel ? 0 : policy.handoffSummaryTier].provider);
  const entry = { id: 'native-compaction-1', ...draft.entries[0] };
  fake.ctx.sessionManager = { getBranch: () => [entry] };
  const next = await fake.route('continuation');
  fake.hooks.session_compact({ compactionEntry: entry });
  assert.equal(fake.events.filter(e => e.type === 'cache_reset').length, 1);
  assert.equal(fake.events.findLast(e => e.type === 'decision').selected.reused, 0);
  assert.equal(next.model.provider, policy.tiers[1].provider);
});

test('summary exception cannot bypass model ownership or leave a successful receipt', () => {
  const legacyPolicy = { ...policy, handoffSummaryUsesPreviousModel: true };
  const state = { ...initialState(), previous: 0, reviewRequired: true };
  assert.equal(nextRoute({ ...base, policy: legacyPolicy, state, purpose: 'handoff-summary', pin: 0 }).blocked, 'invalid-summary-route');
  const accepted = nextRoute({ ...base, policy: legacyPolicy, state, purpose: 'handoff-summary', pin: 0, models: [models[0]] });
  assert.equal(accepted.selected.tier, 0);
  assert.equal(nextRoute({ ...base, state }).selected.tier, 1);
  const events = []; const task = createTask({ policy, emit: e => events.push(e) });
  task.fail('test-summary-failed'); task.finish();
  assert.equal(events.at(-1).failure, 'test-summary-failed');
  assert.equal(events.at(-1).lastStopReason, 'error');
});


async function summaryRepairScenario(t, stops, { maxTokens = 32768, streamSignal, onResponse, beforeStream } = {}) {
  const attempts = [];
  const contexts = [];
  const deadlines = [];
  const physicalModels = models.map(model => ({ ...model, maxTokens }));
  const fake = fakePi(workspace(t), { nativeSummary: async (...args) => {
    contexts.push(args[0]);
    deadlines.push(args[5]);
    assert.deepEqual(args[11], { enabled: false });
    const stream = await args[9](args[1], { messages: [{ role: 'user', content: 'Synthetic original summary prompt' }] },
      { signal: streamSignal ?? args[5] });
    const response = await stream.result();
    // Mirror pinned Pi's rejection of partial checkpoints and provider errors.
    if (response.stopReason === 'length') throw new Error('Summarization hit the token cap');
    if (response.stopReason === 'error') throw new Error(response.errorMessage);
    if (response.stopReason === 'aborted') throw new Error('Summary aborted');
    return { text: 'Complete synthetic summary', usage: response.usage };
  } });
  fake.ctx.modelRegistry.find = (provider, model) => physicalModels.find(entry => entry.model === model && entry.provider === provider);
  fake.ctx.modelRegistry.streamSimple = async (model, context, options) => {
    attempts.push({ model, context, options });
    beforeStream?.(attempts.length);
    const stopReason = stops[attempts.length - 1];
    assert.ok(stopReason, 'No unexpected physical attempt');
    const unknown = stopReason === 'error';
    const output = unknown ? 0 : stopReason === 'length' ? options.maxTokens : 20;
    const response = answer(model, { stopReason, errorMessage: unknown ? '503 service temporarily unavailable' : undefined,
      usage: { input: unknown ? 0 : 10, output, cacheRead: 0, cacheWrite: 0, totalTokens: unknown ? 0 : 10 + output,
        cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, total: unknown ? 0 : 0.005, totalFromProvider: unknown ? null : true } } });
    onResponse?.(response, attempts.length);
    return { result: async () => response };
  };
  const first = await fake.route();
  fake.hooks.message_end({ message: answer(first.model) });
  const shell = { toolName: 'bash', toolCallId: 'repair-shell', input: { command: 'node --version' } };
  assert.equal(fake.hooks.tool_call(shell, fake.ctx).block, true);
  fake.hooks.tool_execution_end({ toolCallId: shell.toolCallId, isError: true });
  const messages = [{ role: 'user', content: 'Synthetic non-heldout context' }, answer(first.model)];
  const run = () => fake.hooks.turn_end({ outcome: 'completed', toolResults: [{}], entries: [],
    context: { contextMessages: messages, llmMessages: messages } }, fake.ctx);
  return { fake, attempts, contexts, deadlines, messages, run };
}

test('summary cap retry meters both attempts, regenerates original context and commits once', async t => {
  const scenario = await summaryRepairScenario(t, ['length', 'stop']);
  const { fake, attempts, contexts, messages } = scenario;
  const draft = await scenario.run();
  assert.deepEqual(attempts.map(a => a.options.maxTokens), [8192, 16384]);
  assert.ok(attempts.every(a => a.model.provider === policy.tiers[policy.handoffSummaryUsesPreviousModel ? 0 : policy.handoffSummaryTier].provider && a.options.reasoning === policy.tiers[policy.handoffSummaryUsesPreviousModel ? 0 : policy.handoffSummaryTier].effort));
  assert.deepEqual(contexts, [messages, messages]);
  assert.equal(contexts[0], contexts[1]);
  assert.equal(draft.entries.length, 1);
  assert.equal(draft.entries[0].summary, 'Complete synthetic summary');
  const decisions = fake.events.filter(e => e.type === 'decision' && e.purpose === 'handoff-summary');
  assert.deepEqual(decisions.map(e => e.selected.output), [8192, 16384]);
  assert.ok(decisions.every(e => e.selected.reserveUsd > 0));
  assert.deepEqual(fake.events.filter(e => e.type === 'usage').map(e => e.sequence), [1, 2, 3]);
  assert.equal(fake.events.filter(e => e.type === 'cache_reset').length, 0);
  const entry = { id: 'repaired-compaction', ...draft.entries[0] };
  fake.ctx.sessionManager = { getBranch: () => [entry] };
  const next = await fake.route('continuation');
  fake.hooks.session_compact({ compactionEntry: entry });
  assert.equal(next.model.provider, policy.tiers[1].provider);
  assert.equal(fake.events.filter(e => e.type === 'cache_reset').length, 1);
  fake.hooks.message_end({ message: answer(next.model) });
  fake.hooks.agent_end();
  const receipt = fake.events.at(-1);
  assert.equal(receipt.completed, 4);
  assert.equal(receipt.unknownUsage, 0);
  assert.equal(receipt.failure, null);
  assert.equal(receipt.normalizedUsd, 0.02);
});

test('summary length twice fails closed with both metered attempts and no compaction', async t => {
  const { fake, attempts, run } = await summaryRepairScenario(t, ['length', 'length']);
  await assert.rejects(run(), /token cap/);
  assert.equal(attempts.length, 2);
  await assert.rejects(fake.route('continuation'), /handoff failed/);
  fake.hooks.agent_end();
  assert.equal(fake.events.at(-1).completed, 3);
  assert.equal(fake.events.at(-1).unknownUsage, 0);
  assert.equal(fake.events.at(-1).normalizedUsd, 0.015);
  assert.equal(fake.events.at(-1).failure, 'native-provider-handoff-summary-failed');
  assert.equal(fake.events.filter(e => e.type === 'cache_reset').length, 0);
});

test('summary 503 is not retried and unknown usage remains reported', async t => {
  const { fake, attempts, run } = await summaryRepairScenario(t, ['error']);
  await assert.rejects(run(), /503/);
  assert.equal(attempts.length, 1);
  fake.hooks.agent_end();
  assert.equal(fake.events.at(-1).unknownUsage, 1);
  assert.equal(fake.events.at(-1).failure, 'native-provider-handoff-summary-failed');
  assert.equal(fake.events.filter(e => e.type === 'cache_reset').length, 0);
});

test('summary cap clamps to physical maximum and cannot retry without a larger cap', async t => {
  const small = await summaryRepairScenario(t, ['length'], { maxTokens: 4096 });
  await assert.rejects(small.run(), /token cap/);
  assert.deepEqual(small.attempts.map(a => a.options.maxTokens), [4096]);
  small.fake.hooks.agent_end();
  const middle = await summaryRepairScenario(t, ['length', 'stop'], { maxTokens: 12000 });
  await middle.run();
  assert.deepEqual(middle.attempts.map(a => a.options.maxTokens), [8192, 12000]);
  assert.deepEqual(middle.fake.events.filter(e => e.type === 'decision' && e.purpose === 'handoff-summary').map(e => e.selected.output), [8192, 12000]);
  middle.fake.hooks.agent_end();
});

test('summary attempts share one 90 second deadline and combine caller cancellation', async t => {
  const deadline = new AbortController();
  const caller = new AbortController();
  const timeouts = [];
  t.mock.method(AbortSignal, 'timeout', ms => { timeouts.push(ms); return deadline.signal; });
  const scenario = await summaryRepairScenario(t, ['length', 'stop'], { streamSignal: caller.signal });
  await scenario.run();
  assert.deepEqual(timeouts, [90000]);
  assert.deepEqual(scenario.deadlines, [deadline.signal, deadline.signal]);
  assert.ok(scenario.attempts.every(a => a.options.signal !== caller.signal));
  caller.abort();
  assert.ok(scenario.attempts.every(a => a.options.signal.aborted));
  scenario.fake.hooks.agent_end();
});

test('expired shared deadline prevents a length retry', async t => {
  const deadline = new AbortController();
  t.mock.method(AbortSignal, 'timeout', () => deadline.signal);
  const scenario = await summaryRepairScenario(t, ['length'], { onResponse: () => deadline.abort() });
  await assert.rejects(scenario.run(), /abort/i);
  assert.equal(scenario.attempts.length, 1);
  scenario.fake.hooks.agent_end();
  assert.equal(scenario.fake.events.at(-1).failure, 'native-provider-handoff-summary-failed');
});

test('unmetered length and thrown pending streams never trigger retries', async t => {
  const unmetered = await summaryRepairScenario(t, ['length'], { onResponse: response => { delete response.usage; } });
  await assert.rejects(unmetered.run(), /token cap/);
  assert.equal(unmetered.attempts.length, 1);
  unmetered.fake.hooks.agent_end();
  assert.equal(unmetered.fake.events.at(-1).unknownUsage, 1);
  const thrown = await summaryRepairScenario(t, ['length'], { beforeStream: () => { throw new Error('Synthetic transport failure'); } });
  await assert.rejects(thrown.run(), /transport failure/);
  assert.equal(thrown.attempts.length, 1);
  thrown.fake.hooks.agent_end();
  assert.equal(thrown.fake.events.filter(e => e.type === 'usage_missing').length, 1);
  assert.equal(thrown.fake.events.at(-1).unknownUsage, 1);
});

test('larger summary retry must pass a fresh budget reservation', async t => {
  const scenario = await summaryRepairScenario(t, ['length'], { onResponse: response => { response.usage.cost.total = 1.9; } });
  await assert.rejects(scenario.run(), /Route blocked: budget/);
  assert.equal(scenario.attempts.length, 1);
  assert.equal(scenario.fake.events.findLast(e => e.type === 'decision').blocked, 'budget');
  scenario.fake.hooks.agent_end();
  assert.equal(scenario.fake.events.at(-1).unknownUsage, 0);
  assert.equal(scenario.fake.events.at(-1).failure, 'native-provider-handoff-summary-failed');
});


test('already cancelled summary caller cannot dispatch an attempt', async t => {
  const caller = new AbortController();
  caller.abort();
  const scenario = await summaryRepairScenario(t, ['stop'], { streamSignal: caller.signal });
  await assert.rejects(scenario.run(), /abort/i);
  assert.equal(scenario.attempts.length, 0);
  assert.equal(scenario.fake.events.filter(e => e.type === 'decision' && e.purpose === 'handoff-summary').length, 0);
  scenario.fake.hooks.agent_end();
  assert.equal(scenario.fake.events.at(-1).unknownUsage, 0);
  assert.equal(scenario.fake.events.at(-1).failure, 'native-provider-handoff-summary-failed');
});
