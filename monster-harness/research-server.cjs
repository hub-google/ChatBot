"use strict";
module.exports=function install({dir,cfg,runCommand,token,html,crypto,fs,path,json}){
 const C=require("./research-core.cjs"),file=path.join(dir,"research.json");
 let projects=fs.existsSync(file)?JSON.parse(fs.readFileSync(file,"utf8")):[];
 let busy=new Set();
 function save(){const tmp=file+".tmp";fs.writeFileSync(tmp,JSON.stringify(projects,null,2),{mode:0o600});fs.renameSync(tmp,file);}
 for(const p of projects){for(const l of p.lanes)if(l.status==="running"){l.status="queued";l.revision++;l.reason="研究工作中斷；重新調度純研究階段。"}C.settle(p)}save();
 const get=id=>projects.find(p=>p.id===id);
 function put(p){const i=projects.findIndex(x=>x.id===p.id);projects[i]=p;save()}
 function command(p,l){return l.phase==="verify"?(p.candidateFormat==="lean"?cfg.leanVerify:cfg.researchVerify):cfg.providers?.[l.phase==="explore"?l.provider:l.reviewer]}
 function demo(p,l){if(l.phase==="explore")return {summary:"DEMO: 模擬研究紀錄",candidate:"DEMO: 候選解 "+l.round};if(l.phase==="review")return {pass:true,checks:Object.fromEntries(p.criteria.map(c=>[c.id,true])),findings:"DEMO"};return {passed:l.round>1,evidence:"DEMO: simulated verifier "+(l.round>1?"pass":"fail")}}
 async function launch(p,l){
   const key=p.id+":"+l.id,revision=++l.revision;busy.add(key);l.status="running";save();
   try{
     const output=p.demo?await Promise.resolve(demo(p,l)):await runCommand(command(p,l),{jobId:p.id,laneId:l.id,role:l.phase,provider:l.phase==="verify"?null:l.phase==="explore"?l.provider:l.reviewer,sessionId:key+":"+l.phase,round:l.round,prompt:C.prompt(p,l),goal:p.goal,criteria:p.criteria,candidate:l.candidate,candidateFormat:p.candidateFormat||"text"});
     const current=get(p.id),lane=current?.lanes.find(x=>x.id===l.id);
     if(current&&lane?.revision===revision&&lane.status==="running"&&["active","paused"].includes(current.status)&&Date.now()<current.deadline)put(C.step(current,l.id,revision,output));
   }catch(e){
     const current=get(p.id),lane=current?.lanes.find(x=>x.id===l.id);
     if(current&&lane?.revision===revision&&lane.status==="running"&&["active","paused"].includes(current.status)){
       // Unknown provider/verification failures must not produce rapid repeated submissions.
       lane.failures=(lane.failures||0)+1;lane.reason=String(e.message).slice(0,3000);lane.status="blocked";C.settle(current);save();
     }
   }finally{busy.delete(key)}
 }
 function tick(){
   const max=Math.min(20,Math.max(1,Math.floor(Number(cfg.researchConcurrency)||4)));let changed=false;
   for(const p of projects){const old=p.status;C.settle(p);if(old!==p.status)changed=true;if(p.status!=="active")continue;
     for(const l of p.lanes){if(l.status!=="queued")continue;if(!p.demo&&!command(p,l)){l.status="waiting";l.revision++;l.reason=l.phase==="verify"?"缺少獨立驗證器；不允許人工輸入通過。":"等待人工網頁交接或授權 runner。";changed=true;continue}
       if(busy.size>=max)break; if(busy.has(p.id+":"+l.id))continue;void launch(p,l);
     }
   }if(changed)save();
 }
 setInterval(tick,500);
 return function handle(req,res,b){
   if(req.method==="GET"&&req.url==="/research"){res.writeHead(200,{"Content-Type":"text/html; charset=utf-8","Cache-Control":"no-store","X-Frame-Options":"DENY","Referrer-Policy":"no-referrer"});res.end(html.replace("__TOKEN__",token));return true}
   if(req.method==="GET"&&req.url==="/research/jobs"){json(res,200,projects.map(p=>({...p,lanes:p.lanes.map(l=>({...l,history:l.history.slice(-3).map(h=>({...h,result:JSON.stringify(h.result).slice(0,4000)})),historyCount:l.history.length,candidate:l.status==="verified"?l.candidate:null,prompt:l.status==="waiting"?C.prompt(p,l):"",configured:!!command(p,l)}))})));return true}
   if(req.method==="POST"&&req.url==="/research/export"){const p=get(b.id);if(!p)throw Error("Unknown project");json(res,200,p);return true}
   if(req.method!=="POST"||!req.url.startsWith("/research/"))return false;
   if(req.url==="/research/new"){const p=C.make(b,crypto.randomUUID());projects.push(p);save();json(res,201,p);return true}
   const p=get(b.id);if(!p)throw Error("Unknown project");
   if(req.url==="/research/pause"){if(p.status==="active")p.status="paused";}
   else if(req.url==="/research/resume"){if(!["paused","blocked","active"].includes(p.status)||Date.now()>=p.deadline)throw Error("Research budget exhausted or completed");p.status="active";for(const l of p.lanes)if(["blocked","waiting"].includes(l.status)){l.status="queued";l.revision++;delete l.reason}}
   else if(req.url==="/research/submit"){
     const l=p.lanes.find(x=>x.id===b.laneId);if(p.demo||p.status!=="active"||!l||l.status!=="waiting"||l.phase==="verify"||command(p,l))throw Error("Only manual web research or review accepts a response");
     const next=C.step(p,l.id,b.revision,b.result);put(next);json(res,200,next);return true;
   }else throw Error("Unknown research action");
   save();json(res,200,p);return true;
 }
};
