import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { createTask } from '../routed/task.mjs';
const policy = JSON.parse(readFileSync(new URL('../routed/policy.json', import.meta.url)));
const models = policy.tiers.map((entry, tier) => ({ ...entry, tier, maxTokens: 20,
  cost: { input: 2, output: 10, cacheRead: 0.2, cacheWrite: 3 } }));
const tokens = { input: 100, output: 20, cacheRead: 30, cacheWrite: 10, totalTokens: 160 };
const cost = { input: 0.2, output: 0.3, cacheRead: 0.01, cacheWrite: 0.02, total: 0.53, totalFromProvider: true };
function fixture() {
  const events = []; let now = 0;
  const task = createTask({ policy: { ...policy, budgetUsd: 100 }, engine: 'threshold',
    clock: () => now++, emit: event => events.push(event), id: 'receipt-test' });
  return { task, events,
    route: (pin = 0, available = models) => task.route({ models: available, messages: [{ role: 'user', content: 'synthetic' }], pin }),
    settle: (model, overrides = {}) => task.settle({ role: 'assistant', provider: model.provider, model: model.model,
      thinkingLevel: model.effort, stopReason: 'stop', usage: { ...tokens, cost: { ...cost } }, ...overrides }),
    finish: () => { task.finish(); return events.at(-1); } };
}
test('provider spend and normalized monetary buckets are separately auditable', () => {
  const f = fixture(); f.settle(f.route());
  const record = f.events.at(-1);
  assert.deepEqual(record.normalizedCost, { input: 0.2, output: 0.3, cacheRead: 0.01, cacheWrite: 0.02 });
  assert.equal(record.normalizedCostSource, 'message.usage.cost');
  assert.match(record.normalizedCostProvenance, /only to total/);
  const r = f.finish();
  assert.equal(r.actualUsd, 0.53); assert.equal(r.providerReportedUsd, 0.53);
  assert.equal(r.catalogUsd, 0); assert.equal(r.normalizedUsd, 0.53);
  assert.deepEqual(r.modelMix[0].tokens, tokens); assert.equal(r.modelMix[0].calls, 1);
  assert.equal(r.cacheHitRate, 30 / 140); assert.equal(r.cacheHitRateDenominatorTokens, 140);
  assert.equal(r.cacheHitRateDenominator, 'cacheRead/(input+cacheRead+cacheWrite)');
  assert.ok(r.pinnedACounterfactualUsd > 0); assert.match(r.pinnedACounterfactualBasis, /not measured savings/);
});
test('catalog and mixed provenance never imply complete provider spend', () => {
  const f = fixture(); f.settle(f.route());
  f.settle(f.route(1), { usage: { ...tokens, cost: { ...cost, totalFromProvider: false } } });
  assert.equal(f.events.at(-1).costSource, 'catalog');
  const r = f.finish(); assert.equal(r.actualUsd, null);
  assert.equal(r.providerReportedUsd, 0.53); assert.equal(r.catalogUsd, 0.53); assert.equal(r.normalizedUsd, 1.06);
  assert.deepEqual(r.costSources, { provider: 1, catalog: 1, unknown: 0 });
  assert.equal(r.modelMix[1].actualUsd, null);
});
test('unflagged synthetic usage and invalid provenance stay unknown', () => {
  for (const flag of [undefined, 'true', 1]) {
    const f = fixture(); f.settle(f.route(), { usage: { ...tokens, cost: { total: 0.005, totalFromProvider: flag } } });
    assert.equal(f.events.at(-1).costSource, 'unknown'); assert.equal(f.events.at(-1).costFromProvider, null);
    const r = f.finish(); assert.equal(r.actualUsd, null); assert.equal(r.normalizedUsd, 0.005);
    assert.equal(r.providerReportedUsd, 0); assert.equal(r.catalogUsd, 0);
  }
});
test('unknown monetary buckets stay null and poison sums without invalidating known total', () => {
  const f = fixture(); f.settle(f.route(), { usage: { ...tokens,
    cost: { total: 1, totalFromProvider: true, input: 0, output: Infinity, cacheRead: -1 } } });
  assert.deepEqual(f.events.at(-1).normalizedCost, { input: 0, output: null, cacheRead: null, cacheWrite: null });
  f.settle(f.route(), { usage: { ...tokens, cost: { ...cost, input: NaN } } });
  const r = f.finish(); assert.equal(r.actualUsd, 1.53);
  assert.deepEqual(r.normalizedCost, { input: null, output: null, cacheRead: null, cacheWrite: null });
});
test('provider/model switches and effort changes are counted independently', () => {
  const f = fixture(); f.settle(f.route());
  const effort = models.map(m => m.tier === 0 ? { ...m, effort: 'high' } : m);
  f.settle(f.route(0, effort));
  const model = effort.map(m => m.tier === 0 ? { ...m, model: 'another' } : m);
  f.settle(f.route(0, model)); f.settle(f.route(1));
  const r = f.finish(); assert.equal(r.providerModelSwitches, 2); assert.equal(r.effortChanges, 2);
  assert.equal(r.modelMix.length, 4); assert.equal(r.calls, 4);
});
test('no-cache rate is zero with input, null with zero or unknown denominator', () => {
  for (const [usage, rate, denominator] of [
    [{ ...tokens, cacheRead: 0, cacheWrite: 0 }, 0, 100],
    [{ ...tokens, input: 0, cacheRead: 0, cacheWrite: 0 }, null, 0],
    [{ ...tokens, cacheWrite: undefined }, null, null]
  ]) {
    const f = fixture(); f.settle(f.route(), { usage: { ...usage, cost } }); const r = f.finish();
    assert.equal(r.cacheHitRate, rate); assert.equal(r.cacheHitRateDenominatorTokens, denominator);
  }
});
test('missing response counts admitted call and makes totals unknown; finish is idempotent', () => {
  const f = fixture(); f.settle(f.route()); f.route(1); const r = f.finish(); f.task.finish();
  assert.equal(f.events.filter(e => e.type === 'task_receipt').length, 1);
  assert.equal(r.calls, 2); assert.equal(r.completed, 1); assert.equal(r.unknownUsage, 1);
  assert.equal(r.actualUsd, null); assert.equal(r.normalizedUsd, null); assert.equal(r.tokens.input, null);
  assert.equal(r.modelMix[1].calls, 1); assert.equal(r.cacheHitRate, null);
});
test('provider total remains known with incomplete tokens while budget uses reserve', () => {
  const f = fixture(); f.settle(f.route(), { usage: { cost: { total: 0, totalFromProvider: true } }, stopReason: 'error' });
  const r = f.finish(); assert.equal(r.actualUsd, 0); assert.equal(r.normalizedUsd, 0);
  assert.equal(r.unknownUsage, 1); assert.ok(r.chargedUsd > 0); assert.equal(r.cacheHitRate, null);
});
test('review floor clears only after matching successful review assistant, preserving sensitive floor', () => {
  const f = fixture(); f.task.requireReview();
  assert.throws(() => f.route(0), /floor-or-unavailable/);
  f.settle(f.route(1), { stopReason: 'error' }); assert.throws(() => f.route(0), /floor-or-unavailable/);
  f.settle(f.route(1), { role: 'tool' }); assert.throws(() => f.route(0), /floor-or-unavailable/);
  f.settle(f.route(1)); f.settle(f.route(0));
  f.task.sensitive(); f.task.requireReview(); f.settle(f.route(1));
  assert.throws(() => f.route(0), /floor-or-unavailable/); f.finish();
});
