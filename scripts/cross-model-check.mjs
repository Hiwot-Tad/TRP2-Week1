import { getModel, completeSimple } from '/opt/pi/node_modules/@earendil-works/pi-ai/dist/compat.js';
import { writeFileSync } from 'node:fs';
const id = process.env.TRP2_GOOGLE_PROBE_MODEL ?? 'gemini-2.5-flash';
if (!/^gemini-[a-z0-9.-]+$/.test(id)) throw new Error('Invalid probe ID');
const report = { at: new Date().toISOString(), googleModel: id, purpose: 'Cross-provider SDK tool-history compatibility; no held-out task', calls: [], passed: false };
const tool = { name: 'add', description: 'Add two integers', parameters: { type: 'object', properties: { left: { type: 'number' }, right: { type: 'number' } }, required: ['left', 'right'], additionalProperties: false } };
const context = { messages: [{ role: 'user', content: 'Call add with left=6 and right=8. After receiving the tool result, reply only with the number.', timestamp: Date.now() }], tools: [tool] };
const scrub = value => {
 let text = String(value ?? '');
 for (const key of ['GEMINI_API_KEY','OPENROUTER_API_KEY']) if (process.env[key]) text = text.replaceAll(process.env[key], '[REDACTED]');
 return text.slice(0,1200);
};
async function call(provider, model, reasoning) {
 let physical = getModel(provider, model);
 if (provider === 'google' && process.env.TRP2_GOOGLE_API === 'openai-completions') {
  physical = { ...physical, api: 'openai-completions', baseUrl: 'https://generativelanguage.googleapis.com/v1beta/openai/',
    compat: { supportsStore: false, supportsDeveloperRole: false, supportsReasoningEffort: true, supportsUsageInStreaming: true } };
  report.googleProtocol = 'openai-completions';
 }
 report.calls.push({ provider, model, reasoning, catalogCost: physical.cost });
 const record = report.calls.at(-1); const started = Date.now();
 const reply = await completeSimple(physical, context, { apiKey: process.env[provider === 'google' ? 'GEMINI_API_KEY' : 'OPENROUTER_API_KEY'], reasoning, maxTokens: 2048, maxRetries: 0, signal: AbortSignal.timeout(90000) });
 Object.assign(record, { stopReason: reply.stopReason, elapsedMs: Date.now()-started, usage: reply.usage, error: reply.errorMessage ? scrub(reply.errorMessage) : null });
 return reply;
}
try {
 report.syntheticForeignHistory = process.env.TRP2_SYNTHETIC_HISTORY === '1';
 const first = report.syntheticForeignHistory ? {
   role: 'assistant', provider: 'openrouter', model: 'nvidia/nemotron-3.5-lightning:free',
   api: 'openai-completions', thinkingLevel: 'off', stopReason: 'toolUse', timestamp: Date.now(),
   content: [{ type: 'toolCall', id: 'synthetic-add-1', name: 'add', arguments: { left: 6, right: 8 } }],
   usage: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, totalTokens: 0, cost: { input:0,output:0,cacheRead:0,cacheWrite:0,total:0 } }
 } : await call('openrouter', 'nvidia/nemotron-3.5-lightning:free', 'off');
 const invocation = first.content.find(part => part.type === 'toolCall');
 if (!invocation || invocation.name !== 'add' || invocation.arguments.left !== 6 || invocation.arguments.right !== 8) throw new Error('First model did not call the expected tool');
 context.messages.push(first, { role: 'toolResult', toolCallId: invocation.id, toolName: 'add', content: [{ type: 'text', text: '14' }], isError: false, timestamp: Date.now() });
 if (process.env.TRP2_NEW_USER_TURN === '1') {
  report.newUserBoundary = true;
  context.messages.push({ role: 'user', content: 'Continue the original request. Use the existing tool result and reply with the number only.', timestamp: Date.now() });
 }
 const second = await call('google', id, 'low');
 const answer = second.content.filter(part => part.type === 'text').map(part => part.text).join('').trim();
 report.passed = second.stopReason === 'stop' && answer === '14';
 report.answerCorrect = answer === '14';
} catch (error) { report.error = scrub(error.message); }
writeFileSync('/evidence/cross-model-' + id + '-' + report.at.replaceAll(':','-').replaceAll('.','-') + '.json', JSON.stringify(report,null,2));
console.log(JSON.stringify({ googleModel: id, passed: report.passed, calls: report.calls.map(({provider,model,stopReason,error})=>({provider,model,stopReason,error})), error: report.error }));
process.exitCode = report.passed ? 0 : 1;
