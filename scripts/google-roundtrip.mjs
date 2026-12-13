// Original bounded same-model SDK tool probe; run only inside Docker.
import { getModel, completeSimple } from '/opt/pi/node_modules/@earendil-works/pi-ai/dist/compat.js';
import { writeFileSync } from 'node:fs';
const id=process.env.TRP2_GOOGLE_PROBE_MODEL ?? 'gemini-3.5-flash-lite';
if(!/^gemini-[a-z0-9.-]+$/.test(id))throw new Error('Invalid model ID');
const model=getModel('google',id);
const report={at:new Date().toISOString(),model:id,provider:'google',reasoning:'low',catalog:{cost:model.cost,maxTokens:model.maxTokens,reasoning:model.reasoning},calls:[],passed:false};
const context={messages:[{role:'user',content:'You must call add with left=6 and right=8. After the tool result, answer only with the digits of the result.',timestamp:Date.now()}],tools:[{name:'add',description:'Add two integers',parameters:{type:'object',properties:{left:{type:'integer'},right:{type:'integer'}},required:['left','right']}}]};
const scrub=x=>String(x??'').replaceAll(process.env.GEMINI_API_KEY,'[REDACTED]').slice(0,5000);
async function call(){const start=Date.now();const r=await completeSimple(model,context,{apiKey:process.env.GEMINI_API_KEY,reasoning:'low',maxTokens:4096,maxRetries:0,signal:AbortSignal.timeout(60000)});report.calls.push({provider:r.provider,model:r.model,stopReason:r.stopReason,usage:r.usage,elapsedMs:Date.now()-start,error:r.errorMessage?scrub(r.errorMessage):null});return r;}
try{const first=await call();const tool=first.content.find(p=>p.type==='toolCall'&&p.name==='add');if(tool&&tool.arguments.left===6&&tool.arguments.right===8){context.messages.push(first,{role:'toolResult',toolCallId:tool.id,toolName:'add',content:[{type:'text',text:'14'}],isError:false,timestamp:Date.now()});const second=await call();report.answer=second.content.filter(p=>p.type==='text').map(p=>p.text).join('').trim();report.passed=second.stopReason==='stop'&&report.answer==='14';}}catch(e){report.error=scrub(e.message);}
writeFileSync('/evidence/google-flash-lite-roundtrip.json',JSON.stringify(report,null,2));console.log(JSON.stringify(report));process.exitCode=report.passed?0:1;
