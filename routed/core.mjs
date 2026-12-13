/** @typedef {{tier: number, usd: number}} Candidate */
/** @typedef {{previous: number|null, candidates: Candidate[], policy: {switchSavingsUsd: number}}} EngineInput */
/** @typedef {(input: EngineInput) => {tier: number|null, confidence: number, reason: string}} Engine */

/** @type {Engine} */
function threshold({ candidates }) {
  return { tier: candidates[0]?.tier ?? null, confidence: 0.5, reason: 'Prefer the lowest eligible tier; confidence is uncalibrated' };
}

/** @type {Engine} */
function cacheAware({ previous, candidates, policy }) {
  const cheapest = [...candidates].sort((a, b) => a.usd - b.usd || a.tier - b.tier)[0];
  const stay = candidates.find(candidate => candidate.tier === previous);
  if (stay && cheapest && stay.usd - cheapest.usd < policy.switchSavingsUsd) {
    return { tier: stay.tier, confidence: 0.5, reason: 'Estimated saving is below the no-switch threshold; confidence is uncalibrated' };
  }
  return { tier: cheapest?.tier ?? null, confidence: 0.5, reason: 'Lowest estimated next-call cost; confidence is uncalibrated' };
}

export const engines = Object.freeze({ threshold, 'cache-aware': cacheAware });

export const identity = model => JSON.stringify([model.provider, model.model, model.effort]);

export function estimate(model, prefix, cache, now, policy) {
  let reused = 0;
  if (cache?.key === identity(model) && now >= cache.at && now - cache.at < policy.cacheTtlMs) {
    for (let index = 0; index < prefix.length && cache.prefix[index]?.hash === prefix[index].hash; index++) {
      reused += prefix[index].tokens;
    }
  }
  if (cache?.observedTokens !== undefined) reused = Math.min(reused, cache.observedTokens);
  if (reused < policy.cacheMinTokens) reused = 0;
  const input = prefix.reduce((sum, entry) => sum + entry.tokens, policy.promptOverheadTokens);
  const uncached = input - reused;
  const output = model.maxTokens;
  const regularRate = Math.max(model.cost.input, model.cost.cacheWrite);
  const usd = (uncached * regularRate + reused * model.cost.cacheRead + output * model.cost.output) / 1e6;
  const reserveUsd = (input * Math.max(regularRate, model.cost.cacheRead) + output * model.cost.output) / 1e6;
  return { tier: model.tier, model: model.model, provider: model.provider, effort: model.effort,
    usd, reserveUsd, reused, input, output, latencyMs: model.latencyMs };
}

export function nextRoute({ policy, models, prefix, state, engine, now, pin = null, purpose = 'work' }) {
  const pressure = state.failures >= policy.errorsToEscalate ||
    Object.values(state.edits).some(count => count >= policy.editsToEscalate);
  const floorReasons = [];
  if (state.sensitive) floorReasons.push('sensitive-path');
  if (state.reviewRequired) floorReasons.push('shell-review');
  if (pressure) floorReasons.push('tool-pressure');
  const summary = purpose === 'handoff-summary';
  if (purpose !== 'work' && !summary) throw new Error('Unknown dispatch purpose');
  if (summary && (pin === null || models.length !== 1 || models[0].tier !== pin || (policy.handoffSummaryUsesPreviousModel ? pin !== state.previous : pin !== policy.handoffSummaryTier))) {
    return { blocked: 'invalid-summary-route' };
  }
  const floor = summary && policy.handoffSummaryUsesPreviousModel ? 0 : Number(floorReasons.length > 0);
  const estimates = models.map(model => estimate(model, prefix, summary ? null : state.cache, now, policy));
  const cooling = pin === null && state.previous !== null &&
    (state.sameModelWorkCalls ?? 0) < (policy.minimumWorkCallsBeforeStepDown ?? 0);
  const eligible = estimates.filter(candidate => candidate.tier >= floor &&
    (!cooling || candidate.tier >= state.previous) &&
    (pin === null || candidate.tier === pin));
  const candidates = eligible.filter(candidate => state.spent + candidate.reserveUsd <= policy.budgetUsd);
  if (!candidates.length) return { floor, floorReasons, estimates, blocked: eligible.length ? 'budget' : 'floor-or-unavailable' };
  const timely = candidates.filter(candidate => candidate.latencyMs <= policy.latencyTargetMs);
  const pool = timely.length ? timely : candidates;
  const engineInput = { previous: state.previous, candidates: pool, policy,
    signals: { toolErrors: state.failures, repeatedEdits: Object.values(state.edits), sensitive: state.sensitive } };
  const advice = engine(engineInput);
  const validAdvice = advice && Number.isFinite(advice.confidence) && advice.confidence >= 0 && advice.confidence <= 1;
  const selected = validAdvice && pool.find(candidate => candidate.tier === advice.tier);
  if (!selected) return { floor, floorReasons, estimates, engineInput, advice, blocked: 'invalid-engine-choice' };
  return { floor, floorReasons, cooling, estimates, engineInput, advice, policyRule: summary ? (policy.handoffSummaryUsesPreviousModel ? 'no-tools-handoff-summary-on-previous-model' : 'no-tools-handoff-summary-on-configured-review-model') : floorReasons.join('+') || (pin === null ? 'engine-within-policy' : 'manual-pin'), selected, latency: timely.length ? 'within-target' : 'target-exceeded' };
}

export function initialState() {
  return { sensitive: false, reviewRequired: false, sameModelWorkCalls: 0, failures: 0, edits: {}, clean: 0, spent: 0, previous: null, cache: null };
}

export function observeTools(state, outcomes, policy) {
  if (!outcomes.length) return state;
  const edits = { ...state.edits };
  let failures = state.failures;
  let clean = state.clean;
  if (outcomes.some(result => result.isError)) {
    failures += outcomes.filter(result => result.isError).length;
    clean = 0;
  } else {
    clean = outcomes.some(result => result.edit) ? 0 : clean + 1;
    if (clean >= policy.cleanCallsToRecover) {
      failures = 0;
      for (const key of Object.keys(edits)) delete edits[key];
      clean = 0;
    }
  }
  // A write burst is pressure even when all edits succeeded.
  for (const result of outcomes) {
    if (result.edit) edits[result.edit] = (edits[result.edit] ?? 0) + 1;
  }
  return { ...state, edits, failures, clean };
}
