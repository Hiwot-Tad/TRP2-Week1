import assert from 'node:assert/strict';
import { mkdtempSync, mkdirSync, readFileSync, rmSync, symlinkSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { engines, estimate, identity, initialState, nextRoute, observeTools } from '../routed/core.mjs';
import { guardTool } from '../routed/paths.mjs';
import { attach } from '../routed/pi.mjs';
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
  attach(pi, { engine: 'threshold', emit: event => events.push(event), ...options });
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
  assert.equal(fake.events.findLast(e => e.type === 'decision').selected.provider, policy.tiers[0].provider);
  const entry = { id: 'native-compaction-1', ...draft.entries[0] };
  fake.ctx.sessionManager = { getBranch: () => [entry] };
  const next = await fake.route('continuation');
  fake.hooks.session_compact({ compactionEntry: entry });
  assert.equal(fake.events.filter(e => e.type === 'cache_reset').length, 1);
  assert.equal(fake.events.findLast(e => e.type === 'decision').selected.reused, 0);
  assert.equal(next.model.provider, policy.tiers[1].provider);
});

test('summary exception cannot bypass model ownership or leave a successful receipt', () => {
  const state = { ...initialState(), previous: 0, reviewRequired: true };
  assert.equal(nextRoute({ ...base, state, purpose: 'handoff-summary', pin: 0 }).blocked, 'invalid-summary-route');
  const accepted = nextRoute({ ...base, state, purpose: 'handoff-summary', pin: 0, models: [models[0]] });
  assert.equal(accepted.selected.tier, 0);
  assert.equal(nextRoute({ ...base, state }).selected.tier, 1);
  const events = []; const task = createTask({ policy, emit: e => events.push(e) });
  task.fail('test-summary-failed'); task.finish();
  assert.equal(events.at(-1).failure, 'test-summary-failed');
  assert.equal(events.at(-1).lastStopReason, 'error');
});
