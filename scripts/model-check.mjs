// Original TRP2 availability probe. Secrets are read only from container env.
// Mount this file read-only; mount only /evidence writable. No task data is read.
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';

const FREE = 'nvidia/nemotron-3.5-lightning:free';
const PAID = 'nvidia/nemotron-3.5-lightning';
const GOOGLE = 'gemini-3.8-flash'; // 3.7 is a documented redirect, not a physical candidate.
const OUTPUT = '/evidence/model-check.json';
const timestamp = new Date().toISOString();
const report = {
  schemaVersion: 1, timestamp, status: 'incomplete',
  limits: { inferenceRequestCeiling: 16, retries: 0, maxOutputTokens: 1024 },
  googleBilling: { accountTier: 'user-declared-free', independentlyVerified: false,
    zeroChargeGuaranteed: false },
  deprecated: { id: 'gemini-3.7-flash', replacement: GOOGLE, tested: false },
  catalogs: {}, account: {}, probes: [], pi: { status: 'unverified', registry: [] },
  readiness: { api: false, pi: false, harbor: 'not-validated-with-this-pair' },
  selectedPair: null, policyChanged: false,
};
const keyGoogle = () => process.env.GEMINI_API_KEY;
const keyRouter = () => process.env.OPENROUTER_API_KEY;
const nativeFetch = globalThis.fetch;
let inferenceRequests = 0;
const stopped = new Set();
const numeric = value => typeof value === 'number' && Number.isFinite(value) && value >= 0;
const field = (object, name) => ({ present: Object.hasOwn(object ?? {}, name),
  value: numeric(object?.[name]) ? object[name] : null });
const pickNumbers = (object, names) => Object.fromEntries(names.map(name => [name, field(object, name)]));
const safeId = value => typeof value === 'string' && /^[a-zA-Z0-9_.:/-]{1,180}$/.test(value) ? value : null;
const presence = value => ({ present: value !== undefined && value !== null,
  nonempty: typeof value === 'string' ? value.length > 0 : Array.isArray(value) ? value.length > 0 : false });
const stopReason = status => ({ 400: 'invalid-request', 401: 'unauthorized', 402: 'credit-required',
  403: 'forbidden', 404: 'not-found', 429: 'quota-or-rate-limit' })[status] ?? 'http-or-transport-failure';
const usage = (u, google = false) => google
  ? pickNumbers(u, ['promptTokenCount', 'candidatesTokenCount', 'totalTokenCount',
    'cachedContentTokenCount', 'thoughtsTokenCount', 'toolUsePromptTokenCount'])
  : { ...pickNumbers(u, ['prompt_tokens', 'completion_tokens', 'total_tokens', 'cost']),
    cache: pickNumbers(u?.prompt_tokens_details, ['cached_tokens', 'cache_write_tokens']),
    thoughts: pickNumbers(u?.completion_tokens_details, ['reasoning_tokens']) };

async function request(provider, path, body) {
  const post = body !== undefined;
  if (post && (stopped.has(provider) || ++inferenceRequests > 16)) return { status: 0, reason: 'request-budget-or-provider-stopped' };
  try {
    const response = await nativeFetch((provider === 'google'
      ? 'https://generativelanguage.googleapis.com/v1beta/' : 'https://openrouter.ai/api/v1/') + path, {
      method: post ? 'POST' : 'GET', redirect: 'error', signal: AbortSignal.timeout(45000),
      headers: { 'Content-Type': 'application/json', ...(provider === 'google'
        ? { 'x-goog-api-key': keyGoogle() } : { Authorization: `Bearer ${keyRouter()}` }) },
      ...(post ? { body: JSON.stringify(body) } : {}),
    });
    if (!response.ok) {
      if (post) stopped.add(provider); // No quota retries or alternative-key attempts.
      await response.body?.cancel();
      return { status: response.status, reason: stopReason(response.status) };
    }
    return { status: response.status, data: await response.json() };
  } catch { if (post) stopped.add(provider); return { status: 0, reason: 'transport-or-json-failure' }; }
}

function routerCatalog(model) {
  if (!model) return null;
  const priceKeys = ['prompt', 'completion', 'request', 'image', 'web_search', 'internal_reasoning', 'input_cache_read', 'input_cache_write'];
  return { id: safeId(model.id), canonical_slug: safeId(model.canonical_slug),
    context_length: field(model, 'context_length'),
    capabilities: ['tools', 'tool_choice', 'reasoning', 'include_reasoning'].filter(p => model.supported_parameters?.includes(p)),
    reasoning: { effortsPresent: Object.hasOwn(model.reasoning ?? {}, 'supported_efforts'),
      supportedEfforts: Array.isArray(model.reasoning?.supported_efforts)
        ? model.reasoning.supported_efforts.filter(e => ['none', 'minimal', 'low', 'medium', 'high', 'xhigh', 'max'].includes(e))
        : model.reasoning?.supported_efforts === null ? null : [] },
    pricing: Object.fromEntries(priceKeys.map(p => [p, { present: Object.hasOwn(model.pricing ?? {}, p),
      value: model.pricing?.[p] !== undefined && numeric(Number(model.pricing[p])) ? Number(model.pricing[p]) : null }])),
    max_completion_tokens: field(model.top_provider, 'max_completion_tokens') };
}

async function catalogs() {
  if (keyGoogle()) {
    const models = [];
    let page;
    let status;
    for (let n = 0; n < 10; n++) {
      const result = await request('google', 'models?pageSize=1000' + (page ? '&pageToken=' + encodeURIComponent(page) : ''));
      status = result.status;
      if (!result.data) { report.catalogs.google = { status, reason: result.reason }; break; }
      models.push(...(result.data.models ?? []));
      page = result.data.nextPageToken;
      if (!page) {
        report.catalogs.google = { status, complete: true, models: models.map(m => ({
          id: safeId(m.name), methods: (m.supportedGenerationMethods ?? []).filter(x =>
            ['generateContent', 'countTokens', 'createCachedContent', 'batchGenerateContent'].includes(x)),
          inputTokenLimit: field(m, 'inputTokenLimit'), outputTokenLimit: field(m, 'outputTokenLimit'),
          thinking: typeof m.thinking === 'boolean' ? m.thinking : null,
        })) };
        break;
      }
    }
    report.catalogs.google ??= { status, complete: false };
  } else report.catalogs.google = { status: 'missing-env-key' };
  if (keyRouter()) {
    const result = await request('openrouter', 'models');
    report.catalogs.openrouter = { status: result.status, reason: result.reason,
      models: result.data?.data?.filter(m => m.id === FREE || m.id === PAID).map(routerCatalog) ?? [] };
    const metadata = await request('openrouter', 'key');
    const d = metadata.data?.data;
    report.account.openrouter = { status: metadata.status, reason: metadata.reason,
      is_free_tier: typeof d?.is_free_tier === 'boolean' ? d.is_free_tier : null,
      ...pickNumbers(d, ['limit', 'limit_remaining', 'usage', 'usage_daily', 'usage_weekly', 'usage_monthly']),
      rate_limit: pickNumbers(d?.rate_limit, ['requests']) };
  } else report.catalogs.openrouter = { status: 'missing-env-key', models: [] };
}

const tool = { name: 'add', description: 'Add two integers.', parameters: {
  type: 'object', properties: { a: { type: 'integer' }, b: { type: 'integer' } }, required: ['a', 'b'] } };
const prompt = 'Call add with a=7 and b=7. After the tool result, answer with its number only.';
// Google's function schema is a subset of JSON Schema.
const googleTool = { ...tool, parameters: { type: tool.parameters.type,
  properties: tool.parameters.properties, required: tool.parameters.required } };
const effortsFor = provider => {
  if (provider === 'google') return ['low', 'high'];
  const model = report.catalogs.openrouter.models?.find(m => m.id === FREE);
  return model?.reasoning.effortsPresent && (model.reasoning.supportedEfforts === null ||
    ['low', 'high'].every(e => model.reasoning.supportedEfforts.includes(e))) ? ['low', 'high'] : ['default'];
};
const zeroProvider = { allow_fallbacks: false, require_parameters: true,
  max_price: { prompt: 0, completion: 0, request: 0 } };
const validCall = c => c?.name === 'add' && c.arguments?.a === 7 && c.arguments?.b === 7;
const answerCorrect = text => typeof text === 'string' && text.trim() === '14';

async function apiProbe(provider, effort) {
  const google = provider === 'google';
  const record = { provider, id: google ? GOOGLE : FREE, effort, kind: 'api', calls: [], toolRoundTrip: false };
  report.probes.push(record);
  const contents = [{ role: 'user', parts: [{ text: prompt }] }];
  const messages = [{ role: 'user', content: prompt }];
  const config = { maxOutputTokens: 1024, thinkingConfig: { thinkingLevel: effort, includeThoughts: true } };
  const first = await request(provider, google ? `models/${GOOGLE}:generateContent` : 'chat/completions', google
    ? { contents, tools: [{ functionDeclarations: [googleTool] }], generationConfig: config,
      toolConfig: { functionCallingConfig: { mode: 'ANY', allowedFunctionNames: ['add'] } } }
    : { model: FREE, messages, tools: [{ type: 'function', function: tool }], tool_choice: 'required',
      max_tokens: 1024, reasoning: effort === 'default' ? { enabled: true } : { effort }, provider: zeroProvider });
  const summarize = r => ({ status: r.status, reason: r.reason, usage: usage(google ? r.data?.usageMetadata : r.data?.usage, google),
    thoughts: google ? {
      present: r.data?.candidates?.[0]?.content?.parts?.some(p => Object.hasOwn(p, 'thought')) ?? false,
      nonempty: r.data?.candidates?.[0]?.content?.parts?.some(p => p.thought && Boolean(p.text)) ?? false,
    } : { details: presence(r.data?.choices?.[0]?.message?.reasoning_details),
      text: presence(r.data?.choices?.[0]?.message?.reasoning) },
    modelId: safeId(google ? r.data?.modelVersion : r.data?.model) });
  record.calls.push(summarize(first));
  if (!first.data) return;
  let secondBody;
  if (google) {
    const content = first.data.candidates?.[0]?.content;
    const calls = content?.parts?.filter(p => p.functionCall).map(p => p.functionCall) ?? [];
    if (calls.length !== 1 || !validCall({ name: calls[0].name, arguments: calls[0].args })) return;
    secondBody = { contents: [...contents, content, { role: 'user', parts: [{ functionResponse: {
      name: 'add', response: { result: 14 } } }] }], tools: [{ functionDeclarations: [googleTool] }],
      generationConfig: config, toolConfig: { functionCallingConfig: { mode: 'NONE' } } };
  } else {
    const message = first.data.choices?.[0]?.message;
    const calls = message?.tool_calls ?? [];
    let args;
    try { args = JSON.parse(calls[0]?.function?.arguments); } catch { return; }
    if (calls.length !== 1 || !validCall({ name: calls[0].function.name, arguments: args })) return;
    secondBody = { model: FREE, messages: [...messages, message, { role: 'tool', tool_call_id: calls[0].id, content: '14' }],
      tools: [{ type: 'function', function: tool }], tool_choice: 'none', max_tokens: 1024,
      reasoning: effort === 'default' ? { enabled: true } : { effort }, provider: zeroProvider };
  }
  const second = await request(provider, google ? `models/${GOOGLE}:generateContent` : 'chat/completions', secondBody);
  record.calls.push(summarize(second));
  record.toolRoundTrip = answerCorrect(google ? second.data?.candidates?.[0]?.content?.parts?.filter(p => !p.thought).map(p => p.text ?? '').join('')
    : second.data?.choices?.[0]?.message?.content);
}

// Guard SDK transport, too: exact model, no paid fallback, header-only Google auth,
// no SDK retries, and raw usage presence captured before Pi inserts defaults.
function guardedFetch(provider, observations, effort) {
  return async (input, init = {}) => {
    const url = new URL(typeof input === 'string' || input instanceof URL ? input : input.url);
    const google = provider === 'google';
    const allowed = google ? url.origin === 'https://generativelanguage.googleapis.com' &&
      url.pathname === `/v1beta/models/${GOOGLE}:streamGenerateContent`
      : url.origin === 'https://openrouter.ai' && url.pathname === '/api/v1/chat/completions';
    if (!allowed || init.method?.toUpperCase() !== 'POST' || stopped.has(provider) || ++inferenceRequests > 16) throw new Error('transport-guard');
    const body = JSON.parse(init.body);
    if (!google) {
      if (body.model !== FREE) throw new Error('model-guard');
      delete body.models;
      delete body.route;
      body.provider = zeroProvider;
      body.reasoning = effort === 'default' ? { enabled: true } : { effort };
    }
    url.searchParams.delete('key');
    const headers = new Headers(init.headers);
    if (google) headers.set('x-goog-api-key', keyGoogle());
    const response = await nativeFetch(url, { ...init, headers, body: JSON.stringify(body), redirect: 'error' });
    observations.push({ status: response.status });
    if (!response.ok) { stopped.add(provider); await response.body?.cancel();
      return new Response('{}', { status: response.status, headers: { 'Content-Type': 'application/json' } }); }
    // Observe usage on the original stream without storing text or reasoning.
    const decoder = new TextDecoder();
    let pending = '';
    return new Response(response.body.pipeThrough(new TransformStream({ transform(chunk, controller) {
      pending += decoder.decode(chunk, { stream: true });
      const lines = pending.split('\n'); pending = lines.pop();
      for (const line of lines) {
        if (!line.startsWith('data:')) continue;
        try { const data = JSON.parse(line.slice(5)); const u = google ? data.usageMetadata : data.usage;
          if (u) observations.push({ rawUsage: usage(u, google) }); } catch { /* SSE terminator */ }
      }
      controller.enqueue(chunk);
    } })), { status: response.status, headers: response.headers });
  };
}

async function piProbes(eligible) {
  let sdk;
  try {
    
    const file = '/opt/pi/node_modules/@earendil-works/pi-ai/dist/compat.js';
    const pkg = JSON.parse(readFileSync(new URL('../package.json', pathToFileURL(file)), 'utf8'));
    const agent = JSON.parse(readFileSync('/opt/pi/node_modules/@earendil-works/pi-coding-agent/package.json', 'utf8'));
    report.pi.version = pkg.version;
    report.pi.agentVersion = agent.version;
    if (pkg.version !== '1.10.0' || agent.version !== '1.10.0') { report.pi.status = 'version-mismatch'; return; }
    sdk = await import(pathToFileURL(file));
    report.pi.status = 'loaded';
  } catch { report.pi.status = 'sdk-load-failed'; return; }
  for (const [provider, id] of [['openrouter', FREE], ['google', GOOGLE], ['google', 'gemini-3.7-flash']]) {
    let model;
    try { model = sdk.getModel(provider, id); } catch { /* no catalog entry */ }
    report.pi.registry.push({ provider, id, present: Boolean(model), reasoning: model?.reasoning ?? null,
      cost: model ? pickNumbers(model.cost, ['input', 'output', 'cacheRead', 'cacheWrite']) : null });
    if (!model || !eligible[provider] || id === 'gemini-3.7-flash' || !model.reasoning) continue;
    for (const effort of effortsFor(provider)) {
      if (stopped.has(provider)) break;
      const r = { provider, id, effort, kind: 'pi-sdk', calls: [], transport: [], toolRoundTrip: false };
      report.probes.push(r);
      const context = { messages: [{ role: 'user', content: prompt, timestamp: Date.now() }], tools: [tool] };
      const options = { apiKey: provider === 'google' ? keyGoogle() : keyRouter(),
        ...(effort === 'default' ? {} : { reasoning: effort }),
        maxTokens: 1024, maxRetries: 0, maxRetryDelayMs: 1, signal: AbortSignal.timeout(45000),
        fetch: guardedFetch(provider, r.transport, effort) };
      try {
        const summarize = message => ({ successful: !['error', 'aborted'].includes(message.stopReason),
          usage: pickNumbers(message.usage, ['input', 'output', 'cacheRead', 'cacheWrite', 'totalTokens']),
          thoughts: presence(message.content?.filter(p => p.type === 'thinking')) });
        const first = await sdk.completeSimple(model, context, options);
        r.calls.push(summarize(first));
        const calls = first.content?.filter(p => p.type === 'toolCall') ?? [];
        if (calls.length !== 1 || !validCall(calls[0]) || !r.calls[0].successful) continue;
        context.messages.push(first, { role: 'toolResult', toolCallId: calls[0].id, toolName: 'add',
          content: [{ type: 'text', text: '14' }], isError: false, timestamp: Date.now() });
        const second = await sdk.completeSimple(model, context, { ...options, signal: AbortSignal.timeout(45000) });
        r.calls.push(summarize(second));
        r.toolRoundTrip = r.calls[1].successful && answerCorrect(second.content?.filter(p => p.type === 'text').map(p => p.text).join(''));
      } catch { r.status = 'sdk-probe-failed'; stopped.add(provider); }
    }
  }
}

async function main() {
  if (process.platform !== 'linux' || !existsSync('/.dockerenv')) throw new Error('container-only');
  await catalogs();
  const free = report.catalogs.openrouter.models?.find(m => m.id === FREE);
  const paid = report.catalogs.openrouter.models?.find(m => m.id === PAID);
  const googlePresent = report.catalogs.google.models?.some(m => m.id === `models/${GOOGLE}` && m.methods.includes('generateContent'));
  const eligible = { openrouter: Boolean(free && ['prompt', 'completion'].every(p => free.pricing[p].value === 0) &&
    Object.values(free.pricing).every(p => !p.present || p.value === 0) &&
    ['tools', 'tool_choice', 'reasoning'].every(p => free.capabilities.includes(p))), google: Boolean(googlePresent) };
  report.eligibility = eligible;
  // Pricing/free-tier documentation was reviewed 2026-12-12. Fail closed when stale.
  if (timestamp.slice(0, 10) !== '2026-12-12') { report.status = 'pricing-review-stale'; return; }
  report.listComparison = { currency: 'USD', unit: 'per-million-tokens', googleId: GOOGLE,
    googleInput: 0.75, googleOutput: 3.75,
    cheapPaidEquivalent: PAID, catalogCanonicalMatch: Boolean(free?.canonical_slug && free.canonical_slug === paid?.canonical_slug),
    inputRatio: paid?.pricing.prompt.value > 0 ? 0.75 / (paid.pricing.prompt.value * 1e6) : null,
    outputRatio: paid?.pricing.completion.value > 0 ? 3.75 / (paid.pricing.completion.value * 1e6) : null };
  for (const provider of ['openrouter', 'google']) for (const effort of effortsFor(provider)) {
    if (eligible[provider] && !stopped.has(provider)) await apiProbe(provider, effort);
  }
  await piProbes(eligible);
  const passes = kind => ['openrouter', 'google'].every(provider => effortsFor(provider).every(effort =>
    report.probes.some(p => p.kind === kind && p.provider === provider && p.effort === effort && p.toolRoundTrip)));
  report.readiness.api = passes('api'); report.readiness.pi = passes('pi-sdk');
  // SDK/API success does not validate TRP2 route enforcement or Harbor integration.
  report.status = report.readiness.api && report.readiness.pi ? 'probes-passed-route-not-validated' : 'not-verified';
  report.inferenceRequests = inferenceRequests;
}

try { await main(); } catch { report.status = 'blocked-or-internal-failure'; }
try { writeFileSync(OUTPUT, JSON.stringify(report, null, 2) + '\n', { mode: 0o600 });
  console.log(JSON.stringify({ status: report.status, readiness: report.readiness }));
} catch { console.log('{"status":"evidence-write-failed"}'); process.exitCode = 1; }
