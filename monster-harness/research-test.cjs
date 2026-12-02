"use strict";
const test=function test(core){
 const {make,step,settle}=core;let n=0;const assert=(x,m)=>{if(!x)throw Error(m);n++};
 const input={goal:"證明命題",criteria:["完整證明","無額外假設"],lanes:4,rounds:3,hours:1};let p=make(input,"P",0);
 assert(p.lanes.length===4&&p.lanes[0].provider!==p.lanes[0].reviewer,"independent roles");
 const submit=(id,r)=>{const l=p.lanes.find(x=>x.id===id);l.status="running";p=step(p,id,l.revision,r,100)};
 submit("L1",{summary:"dead end",candidate:null});assert(p.lanes[0].round===2,"dead end retries");
 submit("L2",{summary:"candidate",candidate:"proof"});assert(p.lanes[1].phase==="review","candidate is not proof");
 submit("L2",{pass:true,checks:{C1:true},findings:"missing"});assert(p.lanes[1].phase==="explore","missing criterion rejected");
 submit("L2",{summary:"new",candidate:"proof 2"});submit("L2",{pass:true,checks:{C1:true,C2:true},findings:""});assert(p.status==="active"&&p.lanes[1].phase==="verify","review cannot complete");
 submit("L2",{passed:false,evidence:"failed theorem check"});assert(p.lanes[1].round===3&&p.status==="active","verifier rejection retries");
 let caught=false;try{step(p,"L1",999,{},100)}catch{caught=true}assert(caught,"stale response rejected");
 submit("L3",{summary:"candidate",candidate:"proof 3"});submit("L3",{pass:true,checks:{C1:true,C2:true},findings:""});submit("L3",{passed:true,evidence:"independent log"});assert(p.status==="done"&&p.winner==="L3"&&p.lanes[0].status==="cancelled","verified winner only");
 assert(settle(make(input,"Q",0),3600000).status==="exhausted","time budget is not completion");
 p=make({...input,rounds:1},"Z",0);for(const l of p.lanes)submit(l.id,{summary:"no proof",candidate:null});assert(p.status==="exhausted","round budget is not completion");
 return n;
};
console.log("PASS "+test(require("./research-core.cjs"))+" research checks");
