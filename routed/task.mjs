import { createHash, randomUUID } from 'node:crypto';
import { engines, estimate, initialState, nextRoute, observeTools } from './core.mjs';

const digest = text => createHash('sha256').update(text).digest('hex');
const finite = value => Number.isFinite(value) && value >= 0;
const usageFields = ['input', 'output', 'cacheRead', 'cacheWrite', 'totalTokens'];
const costFields = usageFields.slice(0, 4);
const buckets = (source, fields) => Object.fromEntries(fields.map(field => [field, finite(source?.[field]) ? source[field] : null]));
// A partial sum is not a known total. Zero is valid only when explicitly reported.
const sum = values => values.every(finite) && finite(values.reduce((a, b) => a + b, 0)) ?
  values.reduce((a, b) => a + b, 0) : null;
const cacheDenominator = 'cacheRead/(input+cacheRead+cacheWrite)';

function accounting(calls) {
  const tokens = Object.fromEntries(usageFields.map(field => [field, sum(calls.map(call => call.tokens[field]))]));
  const normalizedCost = Object.fromEntries(costFields.map(field => [field, sum(calls.map(call => call.normalizedCost[field]))]));
  const denominator = sum([tokens.input, tokens.cacheRead, tokens.cacheWrite]);
  return {
    calls: calls.length, tokens, normalizedCost,
    normalizedUsd: sum(calls.map(call => call.usd)),
    actualUsd: calls.every(call => call.costSource === 'provider') ? sum(calls.map(call => call.usd)) : null,
    // These are identified subtotals; normalizedUsd/actualUsd above describe completeness.
    providerReportedUsd: sum(calls.filter(call => call.costSource === 'provider').map(call => call.usd)),
    catalogUsd: sum(calls.filter(call => call.costSource === 'catalog').map(call => call.usd)),
    costSources: Object.fromEntries(['provider', 'catalog', 'unknown'].map(source =>
      [source, calls.filter(call => call.costSource === source).length])),
    cacheHitRate: denominator !== null && denominator > 0 ? tokens.cacheRead / denominator : null,
    cacheHitRateDenominator: cacheDenominator, cacheHitRateDenominatorTokens: denominator
  };
}

export function summarizePrefix(messages) {
  return messages.map(message => {
    const json = JSON.stringify(message);
    return { hash: digest(json), tokens: Buffer.byteLength(json, 'utf8') };
  });
}

export function createTask({ policy, emit, clock = Date.now, engine = 'cache-aware', id = randomUUID() }) {
  if (!Object.hasOwn(engines, engine)) throw new Error('Unknown routing engine');
  let state = initialState();
  let pending = null;
  let cacheGeneration = 0;
  let outcomes = [];
  let sequence = 0;
  let completed = 0;
  let unknownUsage = 0;
  let successful = 0;
  let lastStopReason = null;
  let closed = false;
  let finished = false;
  let failure = null;
  let pinnedAUsd = 0;
  let pinnedAUnknown = false;
  let lastWorkIdentity = null;
  let latest = null;
  let lastDecision = null;
  const calls = [];
  let previousModel = null;
  let providerModelSwitches = 0;
  let effortChanges = 0;
  const log = (type, data = {}) => { const record = { type, id, policy: policy.version, at: clock(), ...data }; emit(record); return record; };
  log('task_start', { engine });

  return {
    sensitive() { state.sensitive = true; },
    fail(reason) { failure = reason; lastStopReason = 'error'; closed = true; log('task_error', { reason }); },
    requireReview() { state.reviewRequired = true; },
    compact() { cacheGeneration++; state.cache = null; log('cache_reset'); },
    outcome(result) { outcomes.push(result); },
    status() { return { id, engine, spentUsd: state.spent, lastDecision, latest, tier: closed || pending ? null : state.previous }; },
    preview({ models, messages, pin = null }) {
      if (closed || pending) return { blocked: 'routing-state-unavailable' };
      return nextRoute({ policy, models, prefix: summarizePrefix(messages),
        state: observeTools(state, outcomes, policy), engine: engines[engine], now: clock(), pin });
    },
    route({ models, comparisonModels, messages, pin = null, reason, purpose = 'work' }) {
      if (closed || pending) throw new Error('Routing state unavailable');
      state = observeTools(state, outcomes, policy);
      outcomes = [];
      const prefix = summarizePrefix(messages);
      const now = clock();
      const decision = sequence >= policy.maxRequests ? { blocked: 'request-limit' } :
        nextRoute({ policy, models, prefix, state, engine: engines[engine], now, pin, purpose });
      if (comparisonModels && decision.selected) {
        decision.estimates = comparisonModels.map(model => estimate(model, prefix,
          purpose === 'handoff-summary' ? null : state.cache, now, policy));
        decision.comparisonBasis = 'Counterfactual same-request context and output cap; estimates do not grant permission. Native summaries use cold-cache estimates.';
      }
      latest = decision;
      lastDecision = decision.blocked ?? policy.tiers[decision.selected.tier].name;
      log('decision', { sequence: ++sequence, reason, purpose, ...decision });
      if (!decision.selected) throw new Error('Route blocked: ' + decision.blocked);
      const model = models.find(candidate => candidate.tier === decision.selected.tier);
      const key = JSON.stringify([model.provider, model.model, model.effort]);
      if (previousModel) {
        if (previousModel.provider !== model.provider || previousModel.model !== model.model) providerModelSwitches++;
        if ((previousModel.effort ?? null) !== (model.effort ?? null)) effortChanges++;
      }
      previousModel = { ...model };
      pending = { sequence, model, key, prefix, now, cacheGeneration, purpose, pinnedA: models.reduce((a,b) => a.tier > b.tier ? a : b), reserveUsd: decision.selected.reserveUsd };
      state.previous = model.tier;
      return model;
    },
    settle(message) {
      if (!pending) return;
      const usage = message.usage;
      const actual = buckets(usage, usageFields);
      const normalizedCost = buckets(usage?.cost, costFields);
      const usd = finite(usage?.cost?.total) ? usage.cost.total : null;
      const costFromProvider = typeof usage?.cost?.totalFromProvider === 'boolean' ? usage.cost.totalFromProvider : null;
      const costSource = usd === null || costFromProvider === null ? 'unknown' : costFromProvider ? 'provider' : 'catalog';
      const match = message.provider === pending.model.provider && message.model === pending.model.model;
      const success = match && ['stop', 'length', 'toolUse'].includes(message.stopReason);
      const measured = match && usd !== null && (success || usd > 0) &&
        usageFields.every(field => actual[field] !== null);
      if (!measured) unknownUsage++;
      const chargedUsd = measured ? usd : Math.max(usd ?? 0, pending.reserveUsd);
      state.spent += chargedUsd;
      if (success && pending.purpose === 'work') {
        const workKey = JSON.stringify([pending.model.provider, pending.model.model]);
        state.sameModelWorkCalls = workKey === lastWorkIdentity ? state.sameModelWorkCalls + 1 : 1;
        lastWorkIdentity = workKey;
      }
      if (pending.purpose === 'work') {
        const promptTokens = sum([actual.input, actual.cacheRead, actual.cacheWrite]);
        if (!measured || promptTokens === null || actual.output === null || !pending.pinnedA) pinnedAUnknown = true;
        else pinnedAUsd += (promptTokens * Math.max(pending.pinnedA.cost.input, pending.pinnedA.cost.cacheWrite) + actual.output * pending.pinnedA.cost.output) / 1e6;
      }
      completed++;
      if (success) successful++;
      if (success && pending.purpose === 'work' && message.role === 'assistant' && pending.model.tier >= 1) state.reviewRequired = false;
      lastStopReason = match ? message.stopReason : null;
      state.cache = pending.cacheGeneration === cacheGeneration && success && measured && (actual.cacheWrite > 0 || actual.cacheRead > 0) ?
        { key: pending.key, prefix: pending.prefix, at: pending.now, observedTokens: actual.cacheRead + actual.cacheWrite } : null;
      calls.push({ provider: message.provider ?? null, model: message.model ?? null,
        effort: message.thinkingLevel ?? pending.model.effort ?? null, tokens: actual, normalizedCost, usd, costSource });
      log('usage', { sequence: pending.sequence, provider: message.provider, model: message.model,
        effort: message.thinkingLevel ?? null, stopReason: message.stopReason, ...actual, usd, costSource,
        normalizedCost, normalizedCostSource: 'message.usage.cost',
        normalizedCostProvenance: 'normalized buckets; provider provenance applies only to total',
        chargedUsd, measured, costFromProvider, modelMatches: match, elapsedMs: clock() - pending.now });
      pending = null;
      if (!match) closed = true;
    },
    finish() {
      if (finished) return;
      finished = true;
      if (pending) {
        state.spent += pending.reserveUsd;
        log('usage_missing', { sequence: pending.sequence, chargedUsd: pending.reserveUsd });
        calls.push({ provider: pending.model.provider, model: pending.model.model, effort: pending.model.effort ?? null,
          tokens: buckets(null, usageFields), normalizedCost: buckets(null, costFields), usd: null, costSource: 'unknown' });
        unknownUsage++;
        pending = null;
      }
      const mix = new Map();
      for (const call of calls) {
        const key = JSON.stringify([call.provider, call.model, call.effort]);
        if (!mix.has(key)) mix.set(key, []);
        mix.get(key).push(call);
      }
      const modelMix = [...mix.values()].map(group => ({
        provider: group[0].provider, model: group[0].model, effort: group[0].effort, ...accounting(group)
      }));
      log('task_receipt', { decisions: sequence, completed, successful, lastStopReason, unknownUsage,
        ...accounting(calls), modelMix, providerModelSwitches, effortChanges,
        switchCountBasis: 'adjacent admitted routes; effort changes counted independently',
        modelMixBasis: 'reported provider/model/effort (requested effort if absent); missing responses use requested identity',
        pinnedACounterfactualUsd: pinnedAUnknown ? null : pinnedAUsd, pinnedACounterfactualBasis: 'Cold-cache list-price estimate using the routed work prompts and observed token counts. Excludes handoff summaries. Tokenizers, behavior and prompt history would differ in a real pinned A run; not measured savings.',
        chargedUsd: state.spent, budgetUsd: policy.budgetUsd, lastDecision, failure });
      closed = true;
    }
  };
}
