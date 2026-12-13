import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {engines,nextRoute,initialState} from '../routed/core.mjs';
import {createTask} from '../routed/task.mjs';
const policy=JSON.parse(readFileSync(new URL('../routed/policy.json',import.meta.url),'utf8'));
const models=policy.tiers.map((x,tier)=>({...x,tier,maxTokens:100,cost:{input:1,output:1,cacheRead:0.1,cacheWrite:1}}));
const input={policy,models:[models[1]],prefix:[],state:{...initialState(),previous:0,reviewRequired:true},engine:engines.threshold,now:1,pin:1,purpose:'handoff-summary'};
test('configured summary model must satisfy the work floor and configured tier',()=>{
 const decision=nextRoute(input);assert.equal(decision.selected.tier,1);assert.equal(decision.floor,1);
 assert.match(decision.policyRule,/configured-review-model/);
 assert.equal(nextRoute({...input,models:[models[0]],pin:0}).blocked,'invalid-summary-route');
 const unsafe={...policy,handoffSummaryTier:0};
 assert.equal(nextRoute({...input,policy:unsafe,models:[models[0]],pin:0}).blocked,'floor-or-unavailable');
});
test('a review summary cannot clear shell-work requirements',()=>{
 const rows=[];const task=createTask({policy,engine:'threshold',emit:x=>rows.push(x)});task.requireReview();
 task.route({models:[models[1]],messages:[],pin:1,purpose:'handoff-summary'});
 const message={role:'assistant',provider:models[1].provider,model:models[1].model,thinkingLevel:models[1].effort,stopReason:'stop',usage:{input:10,output:10,cacheRead:0,cacheWrite:0,totalTokens:20,cost:{input:0.00001,output:0.00001,cacheRead:0,cacheWrite:0,total:0.00002,totalFromProvider:false}}};
 task.settle(message);assert.ok(task.preview({models,messages:[]}).floorReasons.includes('shell-review'));
 task.route({models,messages:[]});task.settle(message);
 assert.equal(task.preview({models,messages:[]}).floor,0);task.finish();
 assert.equal(rows.filter(r=>r.type==='usage').length,2);
});

test('physical summary switch logs both stay and switch without admitting a lower tier',()=>{
 const rows=[];const task=createTask({policy,engine:'threshold',emit:x=>rows.push(x)});task.requireReview();
 task.route({models:[models[1]],comparisonModels:models,messages:[],pin:1,purpose:'handoff-summary'});
 const record=rows.find(x=>x.type==='decision');
 assert.deepEqual(record.estimates.map(x=>x.tier),[0,1]);
 assert.equal(record.selected.tier,1);assert.equal(record.floor,1);
 assert.deepEqual(record.engineInput.candidates.map(x=>x.tier),[1]);
 assert.equal(record.selected.usd,record.estimates[1].usd);
 assert.match(record.comparisonBasis,/Counterfactual/);task.finish();
});
