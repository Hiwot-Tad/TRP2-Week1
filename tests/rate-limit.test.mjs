import assert from 'node:assert/strict';
import test from 'node:test';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { createGoogleQuotaGate, defaultGoogleQuota, getGoogleQuotaGate } from '../routed/rate-limit.mjs';
import { attach } from '../routed/pi.mjs';
import baseline from '../routed/baseline.mjs';

const policy = JSON.parse(readFileSync(new URL('../routed/policy.json', import.meta.url), 'utf8'));
const messages = [{ role: 'user', content: 'quota ??' }];
const bytes = value => Buffer.byteLength(JSON.stringify(value), 'utf8');
const request = { provider: 'google', model: 'synthetic', messages };
const response = (tokens, extra = {}) => ({ provider: 'google', model: 'synthetic', stopReason: 'stop',
  usage: { input: tokens - 5, cacheRead: 2, cacheWrite: 3 }, ...extra });

function fixture(googleQuota) {
  let now = 0;
  const waits = [];
  const gate = createGoogleQuotaGate({ policy: { googleQuota }, clock: () => now,
    sleep: async ms => { waits.push(ms); now += ms; } });
  return { gate, waits, clock: () => now, advance: ms => { now += ms; } };
}

test('defaults, policy constants, shared process gate and NVIDIA bypass', async () => {
  assert.deepEqual(defaultGoogleQuota, { maxRequests: 14, maxInputTokens: 240000,
    windowMs: 65000, initialOverheadTokens: 8192 });
  assert.equal(getGoogleQuotaGate(policy), getGoogleQuotaGate(policy));
  const { gate, waits } = fixture();
  for (let i = 0; i < 14; i++) await gate.acquire(request);
  for (let i = 0; i < 20; i++) await gate.acquire({ provider: 'nvidia' });
  assert.deepEqual(waits, []);
  await gate.acquire(request);
  assert.deepEqual(waits, [65000]);
  assert.throws(() => createGoogleQuotaGate({ policy: { googleQuota: { maxRequests: 0 } } }), /Invalid/);
});

test('RPM window expires individually and estimate reset retains quota history', async () => {
  const { gate, waits, advance } = fixture({ maxRequests: 2, windowMs: 65 });
  await gate.acquire(request);
  advance(10);
  await gate.acquire(request);
  gate.resetEstimate();
  await gate.acquire(request);
  await gate.acquire(request);
  assert.deepEqual(waits, [55, 10]);
});

test('token pacing uses actual input plus both cache buckets and positive UTF-8 byte growth', async () => {
  const { gate, waits } = fixture({ maxInputTokens: 10000 });
  (await gate.acquire(request)).settle(response(4000));
  const grown = [...messages, { role: 'assistant', content: '??' }];
  const delta = bytes(grown) - bytes(messages);
  await gate.acquire({ ...request, messages: grown });
  const notices = [];
  await gate.acquire({ ...request, onWait: event => notices.push(event) });
  assert.deepEqual(waits, [65000]);
  assert.equal(notices[0].reservedInputTokens, 8000 + delta);
  assert.equal(notices[0].estimatedInputTokens, 4000);
  assert.equal(notices[0].maxInputTokens, 10000);
  assert.equal(notices[0].waitMs, 65000);
});

test('exact token boundary admits, shrinking messages never subtracts tokens', async () => {
  const { gate, waits } = fixture({ maxInputTokens: 10000 });
  (await gate.acquire(request)).settle(response(5000));
  await gate.acquire({ ...request, messages: [] });
  assert.deepEqual(waits, []);
  const notices = [];
  await gate.acquire({ ...request, messages: [], onWait: e => notices.push(e) });
  assert.deepEqual(waits, [65000]);
  assert.equal(notices[0].reservedInputTokens, 10000);
  assert.equal(notices[0].estimatedInputTokens, 5000);
});

test('errors, missing usage, wrong providers and unsettled transport failures retain reservations', async () => {
  for (const unknown of [
    undefined,
    response(5, { stopReason: 'error' }),
    response(5, { stopReason: 'aborted' }),
    response(5, { provider: 'unexpected' }),
    response(5, { usage: undefined }),
    response(5, { usage: { input: 0, cacheRead: 0 } })
  ]) {
    const { gate, waits } = fixture({ maxInputTokens: 16000 });
    const reservation = await gate.acquire(request);
    if (unknown) reservation.settle(unknown);
    const notices = [];
    await gate.acquire({ ...request, onWait: event => notices.push(event) });
    assert.deepEqual(waits, [65000]);
    assert.equal(notices[0].reservedInputTokens, bytes(messages) + 8192);
  }
});

test('error usage can only increase a reservation; failed calls preserve successful estimate', async () => {
  const { gate } = fixture({ maxInputTokens: 20000 });
  (await gate.acquire(request)).settle(response(1000));
  (await gate.acquire(request)).settle(response(19000, { stopReason: 'error' }));
  const notices = [];
  await gate.acquire({ ...request, onWait: event => notices.push(event) });
  assert.equal(notices[0].reservedInputTokens, 20000);
  assert.equal(notices[0].estimatedInputTokens, 1000);
});

test('reset and model change restore fallback; oversized single input fails closed', async () => {
  const { gate, waits } = fixture({ maxInputTokens: 10000 });
  (await gate.acquire(request)).settle(response(1));
  gate.resetEstimate();
  const notices = [];
  await gate.acquire({ ...request, model: 'other', onWait: event => notices.push(event) });
  await gate.acquire({ ...request, onWait: event => notices.push(event) });
  assert.equal(notices[0].estimatedInputTokens, bytes(messages) + 8192);
  await assert.rejects(gate.acquire({ ...request, messages: [{ content: 'x'.repeat(10001) }] }), /single input/);
  assert.equal(waits.length, 2);
});

test('cancellation before and during wait prevents admission without a real timer', async () => {
  const controller = new AbortController();
  const reason = new Error('caller cancelled');
  let pauses = 0;
  const gate = createGoogleQuotaGate({ policy: { googleQuota: { maxRequests: 1 } }, clock: () => 0,
    sleep: async (_ms, { signal }) => {
      pauses++;
      assert.equal(signal, controller.signal);
      controller.abort(reason);
    } });
  await gate.acquire(request);
  await assert.rejects(gate.acquire({ ...request, signal: controller.signal }), error => error === reason);
  assert.equal(pauses, 1);
  await assert.rejects(gate.acquire({ ...request, signal: controller.signal }), error => error === reason);
  assert.equal(pauses, 1);
});

const cost = { input: 0.1, output: 0.1, cacheRead: 0.1, cacheWrite: 0.1 };
const physicals = policy.tiers.map(entry => ({ ...entry, id: entry.model, maxTokens: 32768, cost }));
const answer = (physical, stopReason = 'stop') => ({ role: 'assistant', provider: physical.provider,
  model: physical.id, stopReason, usage: { input: 10, cacheRead: 0, cacheWrite: 0,
    output: 10, totalTokens: 20, cost: { ...cost, total: 0.001, totalFromProvider: true } } });

function fakeRouted(quota, options = {}) {
  const hooks = {};
  const events = [];
  let virtual, command;
  const pi = { on: (name, fn) => { hooks[name] = fn; },
    registerVirtualModel: value => { virtual = value; },
    registerCommand: (_name, value) => { command = value.handler; } };
  attach(pi, { emit: event => events.push({ ...event, configuration: 'Best' }), engine: 'threshold',
    quotaGate: quota.gate, clock: quota.clock, ...options });
  const ctx = { cwd: process.cwd(), model: { provider: 'trp2', id: 'routed' },
    ui: { notify() {} }, modelRegistry: {
      find: (provider, model) => physicals.find(p => p.provider === provider && p.id === model),
      getApiKeyAndHeaders: async () => ({ apiKey: 'synthetic-no-network' }) } };
  return { hooks, events, ctx, pin: value => command(value, ctx),
    route: signal => virtual.route({ messages, reason: 'user', signal }, ctx) };
}

test('Best waits after decision, before return, includes elapsed time and keeps task identity', async () => {
  const quota = fixture({ maxRequests: 1 });
  const fake = fakeRouted(quota);
  fake.pin('off review');
  const first = await fake.route();
  fake.hooks.message_end({ message: answer(first.model) });
  const controller = new AbortController();
  const second = await fake.route(controller.signal);
  fake.hooks.message_end({ message: answer(second.model) });
  const wait = fake.events.find(e => e.type === 'quota_wait');
  const usage = fake.events.filter(e => e.type === 'usage').at(-1);
  assert.equal(wait.id, usage.id);
  assert.equal(wait.configuration, 'Best');
  assert.equal(wait.policy, policy.version);
  assert.equal(usage.elapsedMs, 65000);
  assert.ok(fake.events.findIndex(e => e === wait) > fake.events.findIndex(e => e.type === 'decision'));
  fake.hooks.agent_end();
});

test('Best passes request cancellation to its quota wait and never returns a route', async () => {
  const controller = new AbortController();
  const quota = fixture({ maxRequests: 1 });
  await quota.gate.acquire({ ...request, model: physicals[1].id });
  const acquire = quota.gate.acquire.bind(quota.gate);
  quota.gate.acquire = args => {
    assert.equal(args.signal, controller.signal);
    return acquire({ ...args, onWait: event => { args.onWait(event); controller.abort(); } });
  };
  const fake = fakeRouted(quota);
  fake.pin('off review');
  await assert.rejects(fake.route(controller.signal), /abort/i);
  assert.deepEqual(quota.waits, []);
  fake.hooks.agent_end();
});

test('Google native summary retries share work capacity and preserve payload', async () => {
  const quota = fixture({ maxRequests: 1 });
  let attempts = 0;
  const summaryContext = { systemPrompt: 'Summarize faithfully', messages };
  const fake = fakeRouted(quota, { nativeSummary: async (...args) => {
    const stream = await args[9](args[1], summaryContext, { signal: args[5] });
    const result = await stream.result();
    if (result.stopReason === 'length') throw new Error('token cap');
    return { text: 'synthetic summary', usage: result.usage };
  } });
  fake.pin('off review');
  const work = await fake.route();
  fake.hooks.message_end({ message: answer(work.model) });
  fake.pin('off economy');
  fake.ctx.modelRegistry.streamSimple = async (physical, context, options) => {
    assert.equal(context, summaryContext);
    assert.equal(options.signal.aborted, false);
    attempts++;
    return { result: async () => answer(physical, attempts === 1 ? 'length' : 'stop') };
  };
  const draft = await fake.hooks.turn_end({ outcome: 'completed', toolResults: [{}], entries: [],
    context: { contextMessages: messages, llmMessages: messages } }, fake.ctx);
  assert.equal(draft.entries.length, 1);
  assert.equal(attempts, 2);
  assert.deepEqual(quota.waits, [65000, 65000]);
  assert.equal(fake.events.filter(e => e.type === 'quota_wait').length, 2);
  assert.deepEqual(fake.events.filter(e => e.type === 'usage').map(e => e.elapsedMs), [0, 65000, 65000]);
  fake.hooks.agent_end();
});

test('summary cancellation during quota wait prevents stream dispatch', async () => {
  const controller = new AbortController();
  const quota = fixture({ maxRequests: 1 });
  const acquire = quota.gate.acquire.bind(quota.gate);
  quota.gate.acquire = args => acquire({ ...args, onWait: data => {
    args.onWait(data);
    controller.abort();
  } });
  const fake = fakeRouted(quota, { nativeSummary: async (...args) =>
    args[9](args[1], { messages }, { signal: controller.signal }) });
  fake.pin('off review');
  const work = await fake.route();
  fake.hooks.message_end({ message: answer(work.model) });
  fake.pin('off economy');
  fake.ctx.modelRegistry.streamSimple = () => assert.fail('cancelled summary dispatched');
  await assert.rejects(fake.hooks.turn_end({ outcome: 'completed', toolResults: [{}], entries: [],
    context: { contextMessages: messages, llmMessages: messages } }, fake.ctx), /abort/i);
  assert.deepEqual(quota.waits, []);
  fake.hooks.agent_end();
});

test('baseline async context preserves messages, settles usage, and retains quota across tasks', async t => {
  const directory = mkdtempSync(path.join(tmpdir(), 'trp2-quota-'));
  t.after(() => rmSync(directory, { recursive: true, force: true }));
  const trace = path.join(directory, 'trace.jsonl');
  const saved = { TRP2_CONFIGURATION: process.env.TRP2_CONFIGURATION, TRP2_TRACE: process.env.TRP2_TRACE };
  t.after(() => {
    for (const [key, value] of Object.entries(saved)) {
      if (value === undefined) delete process.env[key];
      else process.env[key] = value;
    }
  });
  process.env.TRP2_CONFIGURATION = 'A';
  process.env.TRP2_TRACE = trace;
  const quota = fixture({ maxRequests: 1 });
  const hooks = {};
  baseline({ on: (name, fn) => { hooks[name] = fn; } }, { quotaGate: quota.gate, clock: quota.clock });
  const model = physicals[1];
  const ctx = { model, thinkingLevel: model.effort, modelRegistry: { find: () => model } };
  const event = { messages };
  assert.equal(await hooks.context(event, ctx), undefined);
  hooks.message_end({ message: answer(model) });
  hooks.agent_end();
  assert.equal(await hooks.context(event, ctx), undefined);
  assert.equal(event.messages, messages);
  hooks.message_end({ message: answer(model) });
  hooks.agent_end();
  const events = readFileSync(trace, 'utf8').trim().split('\n').map(JSON.parse);
  const wait = events.find(e => e.type === 'quota_wait');
  const usage = events.filter(e => e.type === 'usage').at(-1);
  assert.deepEqual(quota.waits, [65000]);
  assert.equal(wait.id, usage.id);
  assert.equal(wait.policy, usage.policy);
  assert.equal(wait.configuration, 'A');
  assert.equal(usage.elapsedMs, 65000);
});
