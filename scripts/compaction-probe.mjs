// Review before execution. Offline protocol probe, NOT a live-inference test.
// Intended container command (parent must review first):
// docker run --rm --network none --read-only --tmpfs /tmp:rw,nosuid,nodev 
//   --mount type=bind,src=<repo>/scripts/compaction-probe.mjs,dst=/tmp/compaction-probe.mjs,readonly 
//   --entrypoint node trp2-routed:0.1.0 /tmp/compaction-probe.mjs
// Uses Pi's real session.compact(), preparation, routing and summary persistence.
// Only stream output and credential availability are synthetic. No API keys.
import assert from 'node:assert/strict';
import { mkdtempSync, readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';

assert.equal(process.platform, 'linux', 'Container-only probe');
globalThis.fetch = async () => { throw new Error('Probe forbids network'); };
const root = '/opt/pi/node_modules/@earendil-works/pi-coding-agent';
assert.equal(JSON.parse(readFileSync(root + '/package.json')).version, '1.10.0');
const { createAgentSession, DefaultResourceLoader, ModelRuntime, SessionManager, SettingsManager } =
  await import(root + '/dist/index.js');
const { markRuntimeStreamFunction } = await import(root + '/dist/core/agent-session.js');
const cwd = mkdtempSync(path.join(tmpdir(), 'trp2-compaction-probe-'));
const records = [];
const log = (type, data = {}) => { const event = { type, ...data }; records.push(event); console.log(JSON.stringify(event)); };
const credentials = { read: async () => undefined, list: async () => [],
  modify: async () => { throw new Error('No credential writes permitted'); },
  delete: async () => { throw new Error('No credential writes permitted'); } };
const runtime = await ModelRuntime.create({ credentials, modelsPath: null, allowModelNetwork: false, refreshOnCreate: false });
const physical = runtime.getModels().find(model => model.provider === 'google' && model.input?.includes('text'));
assert.ok(physical, 'Installed catalog must have a Google chat model');
// Test-only availability stand-in: real virtual resolveModel still runs its router
// and catalog validation. This does not test authentication or physical inference.
const configured = runtime.hasConfiguredAuth.bind(runtime);
runtime.hasConfiguredAuth = provider => provider === physical.provider || configured(provider);
runtime.getAuth = async () => undefined;
runtime.registerVirtualModel({ provider: 'compaction-probe', id: 'routed', name: 'Offline compaction probe', input: ['text'],
  route: async request => {
    log('route', { reason: request.reason, provider: physical.provider, model: physical.id });
    return { model: physical, thinkingLevel: 'off' };
  } });
const settingsManager = SettingsManager.inMemory({ compaction: { enabled: false, keepRecentTokens: 32, reserveTokens: 128 },
  retry: { enabled: false, provider: { maxRetries: 0 } }, cacheWarming: 'off', enableAnalytics: false });
const sessionManager = SessionManager.inMemory(cwd);
const syntheticUsage = { input: 100, output: 12, cacheRead: 0, cacheWrite: 0, totalTokens: 112,
  cost: { input: 0.001, output: 0.002, cacheRead: 0, cacheWrite: 0, total: 0.003, totalFromProvider: false } };
for (let turn = 0; turn < 4; turn++) {
  sessionManager.appendMessage({ role: 'user', content: [{ type: 'text', text: ('Synthetic turn ' + turn + ': context detail. ').repeat(40) }], timestamp: 1000 + turn * 2 });
  sessionManager.appendMessage({ role: 'assistant', provider: physical.provider, model: physical.id, api: physical.api,
    content: [{ type: 'text', text: 'Synthetic answer. '.repeat(40) }], usage: structuredClone(syntheticUsage),
    stopReason: 'stop', timestamp: 1001 + turn * 2 });
}
let session;
let summaryCalls = 0;
let summaryMessageEnds = 0;
let summaryPhase = false;
let successfulCompactions = 0;
const loader = new DefaultResourceLoader({ cwd, agentDir: cwd, settingsManager,
  noExtensions: true, noSkills: true, noPromptTemplates: true, noThemes: true, noContextFiles: true,
  extensionFactories: [pi => {
    pi.on('session_before_compact', event => {
      summaryPhase = true;
      log('session_before_compact', { reason: event.reason, splitTurn: event.preparation.isSplitTurn });
    });
    pi.on('message_end', event => { if (summaryPhase && event.message.role === 'assistant') summaryMessageEnds++; });
    pi.on('session_compact', event => {
      successfulCompactions++;
      log('compaction_usage', { entryId: event.compactionEntry.id, usage: event.compactionEntry.usage,
        source: 'session_compact.compactionEntry.usage', synthetic: true });
      // Proposed ledger reset hook; Pi itself does not emit an event named cache_reset.
      log('cache_reset', { source: 'probe session_compact observer', synthetic: true });
    });
    pi.on('session_compact_failed', event => log('session_compact_failed', { reason: event.reason, errorMessage: event.errorMessage }));
  }] });
try {
  await loader.reload();
  ({ session } = await createAgentSession({ cwd, agentDir: cwd, modelRuntime: runtime,
    model: runtime.getModel('compaction-probe', 'routed'), thinkingLevel: 'off', tools: [],
    resourceLoader: loader, settingsManager, sessionManager }));
  // Replace only the transport in this offline probe. No provider handler is called.
  const fakeStream = async (model, context, options) => {
    assert.ok(summaryPhase, 'Unexpected request outside compaction');
    assert.equal(options.cacheRetention, 'none');
    summaryCalls++;
    const message = { role: 'assistant', provider: model.provider, model: model.id, api: model.api,
      thinkingLevel: 'off', content: [{ type: 'text', text: 'Synthetic compacted history with retained context.' }],
      usage: structuredClone(syntheticUsage), stopReason: 'stop', timestamp: 2000 + summaryCalls };
    log('summary_stream_usage', { call: summaryCalls, provider: model.provider, model: model.id,
      usage: message.usage, synthetic: true });
    return { result: async () => message };
  };
  session.agent.streamFunction = fakeStream;
  markRuntimeStreamFunction(fakeStream, runtime);
  await session.bindExtensions({ onError: event => { throw new Error(event.message); } });
  const result = await session.compact('Preserve the synthetic objective and unfinished work.');
  assert.ok(summaryCalls > 0, 'Must execute actual default summarization');
  assert.equal(successfulCompactions, 1);
  assert.equal(summaryMessageEnds, 0, 'Summary assistant does not enter normal message_end pipeline');
  assert.ok(records.some(event => event.type === 'route' && event.reason === 'direct'));
  assert.equal(records.filter(event => event.type === 'cache_reset').length, 1);
  assert.equal(result.usage.totalTokens, summaryCalls * syntheticUsage.totalTokens);
  assert.equal(result.usage.cost.totalFromProvider, false);
  log('probe_pass', { summaryCalls, summaryMessageEnds, successfulCompactions,
    limitation: 'Unrun until parent review; when run, verifies synthetic transport through real manual compaction only; no provider or automatic-threshold validation.' });
} finally {
  session?.dispose();
}
