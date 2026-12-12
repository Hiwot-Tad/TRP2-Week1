import { getModels, completeSimple } from '/opt/pi/node_modules/@earendil-works/pi-ai/dist/compat.js';
import { writeFileSync } from 'node:fs';
const available=getModels('nvidia').filter(m=>/nemotron-3.5-lightning/.test(m.id));
const report={at:new Date().toISOString(),catalog:available.map(m=>({id:m.id,api:m.api,reasoning:m.reasoning,cost:m.cost,maxTokens:m.maxTokens,baseUrl:m.baseUrl})),calls:[],passed:false};
const model=available[0];
if(model){
 const context={messages:[{role:'user',content:'You must call add with left=6 and right=8. After receiving the tool result, reply with only the digits of the result and no other text.',timestamp:Date.now()}],tools:[{name:'add',description:'Add two numbers',parameters:{type:'object',properties:{left:{type:'number'},right:{type:'number'}},required:['left','right']}}]};
 const options={apiKey:process.env.NVIDIA_API_KEY,reasoning:'off',maxTokens:1024,maxRetries:0,signal:AbortSignal.timeout(45000)};
 const summarize=m=>({provider:m.provider,model:m.model,stopReason:m.stopReason,usage:m.usage,error:m.errorMessage?String(m.errorMessage).replaceAll(process.env.NVIDIA_API_KEY,'[REDACTED]').slice(0,700):null});
 const first=await completeSimple(model,context,options);report.calls.push(summarize(first));
 const call=first.content.find(p=>p.type==='toolCall'&&p.name==='add');
 if(call&&call.arguments.left===6&&call.arguments.right===8){
  context.messages.push(first,{role:'toolResult',toolCallId:call.id,toolName:'add',content:[{type:'text',text:'14'}],isError:false,timestamp:Date.now()});
  const second=await completeSimple(model,context,{...options,signal:AbortSignal.timeout(45000)});report.calls.push(summarize(second));
  report.answerText=second.content.filter(p=>p.type==='text').map(p=>p.text).join('').trim();
  report.passed=second.stopReason==='stop'&&second.content.filter(p=>p.type==='text').map(p=>p.text).join('').trim()==='14';
 }
}
writeFileSync('/evidence/nvidia-pi-roundtrip-confirmation.json',JSON.stringify(report,null,2));console.log(JSON.stringify(report));process.exitCode=report.passed?0:1;
