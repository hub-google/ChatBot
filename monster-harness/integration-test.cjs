"use strict";
const assert=require("node:assert/strict"),fs=require("node:fs"),os=require("node:os"),path=require("node:path"),net=require("node:net"),{spawn}=require("node:child_process");
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function until(f,ms=15000){const end=Date.now()+ms;while(Date.now()<end){try{const v=await f();if(v)return v}catch{}await sleep(100)}throw Error("Timed out")}
async function main(){
 const tmp=fs.mkdtempSync(path.join(os.tmpdir(),"harness-test-"));const socket=net.createServer();await new Promise(r=>socket.listen(0,"127.0.0.1",r));const port=socket.address().port;await new Promise(r=>socket.close(r));const base="http://127.0.0.1:"+port;let child,token;
 async function start(){child=spawn(process.execPath,[path.join(__dirname,"server.cjs")],{env:{...process.env,HARNESS_PORT:String(port),HARNESS_DATA:tmp,HARNESS_CONFIG:""},stdio:"ignore"});token=await until(async()=>{const r=await fetch(base+"/research");if(!r.ok)return null;return (await r.text()).match(/const token="([a-f0-9]+)"/)?.[1]})}
 async function stop(){if(!child||child.exitCode!==null)return;const done=new Promise(r=>child.once("exit",r));child.kill();await done;}
 async function req(route,data,expected=200){const r=await fetch(base+route,{method:data?"POST":"GET",headers:{"X-Harness-Token":token,"Content-Type":"application/json","Origin":base},body:data?JSON.stringify(data):undefined});const j=await r.json();assert.equal(r.status,expected,JSON.stringify(j));return j}
 const list=()=>req("/research/jobs");const find=async id=>(await list()).find(x=>x.id===id);
 try{
  await start();assert.equal((await fetch(base+"/research/jobs")).status,403);
  const baseInput={goal:"test theorem",criteria:["C"],lanes:3,rounds:3,hours:1};
  const demo=await req("/research/new",{...baseInput,demo:true},201);
  const done=await until(async()=>{const p=await find(demo.id);return p.status==="done"&&p});assert.equal(done.demo,true);assert.ok(done.winner);assert.equal(done.lanes.find(l=>l.id===done.winner).round,2);
  const real=await req("/research/new",baseInput,201);
  let p=await until(async()=>{const p=await find(real.id);return p.lanes.every(l=>l.status==="waiting")&&p});
  const lane=p.lanes[0];
  await req("/research/submit",{id:p.id,laneId:lane.id,revision:lane.revision+1,result:{summary:"stale",candidate:null}},400);
  await req("/research/submit",{id:p.id,laneId:lane.id,revision:lane.revision,result:{summary:"candidate",candidate:"proof"}});
  p=await until(async()=>{const p=await find(real.id);return p.lanes[0].status==="waiting"&&p.lanes[0].phase==="review"&&p});
  await req("/research/submit",{id:p.id,laneId:lane.id,revision:p.lanes[0].revision,result:{pass:true,checks:{C1:true},findings:""}});
  p=await until(async()=>{const p=await find(real.id);return p.lanes[0].status==="waiting"&&p.lanes[0].phase==="verify"&&p});
  await req("/research/submit",{id:p.id,laneId:lane.id,revision:p.lanes[0].revision,result:{passed:true,evidence:"fake"}},400);
  await stop();await start();p=await find(real.id);assert.equal(p.lanes[0].phase,"verify");assert.notEqual(p.status,"done");
  const full=await req("/research/export",{id:p.id});assert.equal(full.lanes[0].history.length,2);
  console.log("PASS research HTTP demo, stale result, manual verifier rejection, persistence, export");
 }finally{await stop();fs.rmSync(tmp,{recursive:true,force:true})}
}
main().catch(e=>{console.error(e);process.exitCode=1});
