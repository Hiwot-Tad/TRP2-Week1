// Offline actual Pi 1.10.0 retry/ledger integration; no API keys or inference.
import assert from 'node:assert/strict';
import {mkdtempSync,mkdirSync,writeFileSync,readFileSync} from 'node:fs';
import {attach} from '/opt/trp2/routed/pi.mjs';
assert.equal(process.platform,'linux');globalThis.fetch=async()=>{throw Error('Network forbidden')};
const root='/opt/pi/node_modules/@earendil-works/pi-coding-agent';
const {createAgentSession,DefaultResourceLoader,ModelRuntime,SessionManager,SettingsManager}=await import(root+'/dist/index.js');
assert.equal(JSON.parse(readFileSync(root+'/package.json')).version,'1.10.0');
const cwd=mkdtempSync('/tmp/retry-ledger-');mkdirSync(cwd+'/auth');writeFileSync(cwd+'/auth/rules.js','// synthetic');
const runtime=await ModelRuntime.create({credentials:{read:async()=>undefined,list:async()=>[],modify:async()=>{},delete:async()=>{}},modelsPath:null,allowModelNetwork:false,refreshOnCreate:false});
runtime.hasConfiguredAuth=()=>true;runtime.getAuth=async()=>undefined;
let definition;const rows=[];let calls=0;const errors=[];
const settings=SettingsManager.inMemory({retry:{enabled:true,maxRetries:2,baseDelayMs:1,maxAgentDelayMs:5,provider:{maxRetries:0}},compaction:{enabled:false},enableAnalytics:false});
const sentinel={provider:'trp2',id:'routed',name:'Synthetic retry router',input:['text'],route:()=>{throw Error('Unbound')}};
runtime.registerVirtualModel(sentinel);
const loader=new DefaultResourceLoader({cwd,agentDir:cwd,settingsManager:settings,noExtensions:true,noSkills:true,noPromptTemplates:true,noThemes:true,noContextFiles:true,extensionFactories:[pi=>{
 const facade={on:pi.on.bind(pi),registerCommand:pi.registerCommand.bind(pi),registerVirtualModel:d=>{definition=d;pi.registerVirtualModel({...d,route:(request,ctx)=>{ctx.modelRegistry.getApiKeyAndHeaders=async()=>({apiKey:'synthetic-not-a-key'});return d.route(request,ctx)}})}};
 attach(facade,{scope:['auth/rules.js'],emit:r=>rows.push({...r,synthetic:true})});
}]});
let session;const timeout=setTimeout(()=>{throw Error('Offline retry timeout')},15000);timeout.unref();
try{
 await loader.reload();({session}=await createAgentSession({cwd,agentDir:cwd,modelRuntime:runtime,model:runtime.getModel('trp2','routed'),thinkingLevel:'off',tools:[],resourceLoader:loader,settingsManager:settings,sessionManager:SessionManager.inMemory(cwd)}));
 session.agent.streamFunction=async(model)=>{calls++;assert.ok(calls<=2);const failed=calls===1;const message={role:'assistant',provider:model.provider,model:model.id,api:model.api,thinkingLevel:'low',content:failed?[]:[{type:'text',text:'Synthetic retry completed'}],stopReason:failed?'error':'stop',errorMessage:failed?'503 Service Unavailable':undefined,timestamp:Date.now(),usage:{input:failed?0:12,output:failed?0:4,cacheRead:0,cacheWrite:0,totalTokens:failed?0:16,cost:{input:0,output:0,cacheRead:0,cacheWrite:0,total:0,totalFromProvider:false}}};return{async *[Symbol.asyncIterator](){yield failed?{type:'error',reason:'error',error:message}:{type:'done',reason:'stop',message}},result:async()=>message}};
 await session.bindExtensions({onError:e=>errors.push(e)});await session.prompt('Reply with the synthetic completion text.');
 assert.deepEqual(errors,[]);assert.equal(calls,2);assert.equal(rows.filter(r=>r.type==='task_start').length,1);assert.equal(rows.filter(r=>r.type==='task_receipt').length,1);assert.equal(new Set(rows.map(r=>r.id)).size,1);assert.deepEqual(rows.filter(r=>r.type==='decision').map(r=>r.sequence),[1,2]);assert.equal(rows.at(-1).unknownUsage,1);
 writeFileSync('/evidence/retry-ledger-probe.json',JSON.stringify({passed:true,synthetic:true,sdk:'1.10.0',physical_attempts:calls,task_ledgers:1,receipts:1,unknown_usage:1,scope:'Offline synthetic transport only; native Pi retry and extension lifecycle'},null,2));writeFileSync('/evidence/retry-ledger-probe.jsonl',rows.map(r=>JSON.stringify(r)).join('\n')+'\n');console.log('PASS: native retry retains one ledger, two attempts, unknown error usage');
}finally{clearTimeout(timeout);session?.dispose();}
