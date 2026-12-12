import { writeFileSync } from 'node:fs';
import * as sdk from '/opt/pi/node_modules/@earendil-works/pi-ai/dist/compat.js';
const report={at:new Date().toISOString(),status:'incomplete',sdkProviders:(sdk.getProviders?.()??[]).filter(p=>/nvidia|nim/i.test(p)),models:[]};
try {
 const response=await fetch('https://integrate.api.nvidia.com/v1/models',{headers:{Authorization:'Bearer '+process.env.NVIDIA_API_KEY},signal:AbortSignal.timeout(30000)});
 report.status=response.status;
 if(response.ok){const data=await response.json();report.models=(data.data??[]).filter(m=>/nemotron/i.test(m.id)).map(m=>({id:m.id,owned_by:m.owned_by}));}
 else await response.body?.cancel();
}catch(error){report.status='request-failed';report.error=error.name;}
writeFileSync('/evidence/nvidia-catalog-check.json',JSON.stringify(report,null,2));
console.log(JSON.stringify(report));
