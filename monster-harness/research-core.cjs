"use strict";
module.exports=(function core(){
  const allowed=["GPT","Gemini"];
  const directions=["直接證明：從定義與已知定理出發","反例搜尋：檢查邊界及隱含假設","等價命題：尋找可驗證的轉換","文獻與局部引理：建立可重用的子成果","獨立方法：避免沿用其他組的未驗證假設"];
  const copy=x=>JSON.parse(JSON.stringify(x));
  function str(x,n){if(typeof x!=="string"||!x.trim()||x.length>n)throw Error("Invalid or oversized text");return x.trim()}
  function integer(x,min,max){x=Number(x);if(!Number.isInteger(x)||x<min||x>max)throw Error("Invalid budget");return x}
  function make(input,id,now=Date.now()){
    const goal=str(input.goal,10000);
    if(!Array.isArray(input.criteria)||!input.criteria.length||input.criteria.length>100)throw Error("Provide fixed acceptance criteria");
    const criteria=input.criteria.map((x,i)=>({id:"C"+(i+1),label:str(x,2000)}));
    const lanes=integer(input.lanes??4,2,20),rounds=integer(input.rounds??30,1,500),hours=integer(input.hours??24,1,720);
    const custom=input.directions;if(custom!==undefined&&(!Array.isArray(custom)||custom.length!==lanes))throw Error("One direction per lane");
    const candidateFormat=input.candidateFormat??"text";if(!["text","lean"].includes(candidateFormat))throw Error("Unknown candidate format");
    return {id,goal,criteria,candidateFormat,created:now,deadline:now+hours*3600000,hours,rounds,status:"active",winner:null,demo:input.demo===true,
      lanes:Array.from({length:lanes},(_,i)=>({id:"L"+(i+1),direction:custom?str(custom[i],2000):directions[i%directions.length]+" / 獨立分支 "+(i+1),provider:allowed[i%2],reviewer:allowed[(i+1)%2],round:1,phase:"explore",status:"queued",revision:0,feedback:"",candidate:null,review:null,verification:null,history:[]}))};
  }
  function settle(p,now=Date.now()){
    if(p.status==="done")return p;
    if(now>=p.deadline){p.status="exhausted";p.reason="時間預算耗盡，尚無經驗證的完整成果";return p;}
    if(p.status==="paused")return p;
    if(p.lanes.every(l=>["exhausted","blocked"].includes(l.status))){p.status=p.lanes.some(l=>l.status==="blocked")?"blocked":"exhausted";p.reason="沒有可執行的研究分支，尚未完成";}
    else {p.status="active";delete p.reason}
    return p;
  }
  function retry(p,l,reason){
    l.feedback=reason;l.lastCandidate=l.candidate;l.candidate=null;l.review=null;l.verification=null;
    if(l.round>=p.rounds){l.status="exhausted";return;}
    l.round++;l.phase="explore";l.status="queued";
  }
  function step(p,laneId,revision,result,now=Date.now()){
    p=copy(p);const l=p.lanes.find(x=>x.id===laneId);
    if(!l||l.revision!==revision||!["waiting","running"].includes(l.status)||!["active","paused"].includes(p.status)||now>=p.deadline)throw Error("Stale or inactive result");
    if(l.phase==="explore"){
      const summary=str(result?.summary,30000),candidate=result?.candidate===null?null:str(result?.candidate,250000);
      l.history.push({at:now,round:l.round,phase:l.phase,result:{summary,candidate}});
      l.summary=summary;l.candidate=candidate;
      if(candidate===null){retry(p,l,"尚無完整候選解。改變方法並保留可重用引理。");}
      else if(candidate===l.lastCandidate){retry(p,l,"候選解與上一個失敗版本完全相同，必須實質修正或更換方向。");}
      else{l.phase="review";l.status="queued";}
    }else if(l.phase==="review"){
      if(typeof result?.pass!=="boolean"||!result.checks||typeof result.checks!=="object"||Array.isArray(result.checks)||typeof result.findings!=="string"||result.findings.length>30000)throw Error("Invalid review");
      const checks=Object.fromEntries(p.criteria.map(c=>[c.id,result.checks[c.id]===true]));
      l.review={pass:result.pass,checks,findings:result.findings};l.history.push({at:now,round:l.round,phase:l.phase,result:l.review});
      if(result.pass&&p.criteria.every(c=>checks[c.id])){l.phase="verify";l.status="queued";}
      else retry(p,l,"獨立審查退回："+result.findings+"；未通過："+p.criteria.filter(c=>!checks[c.id]).map(c=>c.id).join(","));
    }else if(l.phase==="verify"){
      if(typeof result?.passed!=="boolean"||typeof result.evidence!=="string"||!result.evidence.trim()||result.evidence.length>100000)throw Error("Independent verifier evidence required");
      l.verification={passed:result.passed,evidence:result.evidence};l.history.push({at:now,round:l.round,phase:l.phase,result:l.verification});
      if(result.passed&&l.review?.pass&&p.criteria.every(c=>l.review.checks[c.id]===true)){
        l.status="verified";p.winner=l.id;p.status="done";p.finished=now;
        for(const other of p.lanes)if(other.id!==l.id&&!["exhausted","blocked"].includes(other.status))other.status="cancelled";
      }else retry(p,l,"獨立驗證失敗："+result.evidence.slice(0,12000));
    }else throw Error("Invalid phase");
    l.revision++;l.failures=0;delete l.retryAt;delete l.reason;return settle(p,now);
  }
  function prompt(p,l){
    const base="研究目標："+p.goal+"\n固定驗收：\n"+p.criteria.map(c=>c.id+" "+c.label).join("\n")+"\n分支："+l.direction+" / 第 "+l.round+" 輪\n";
    if(l.phase==="explore"){
      const format=p.candidateFormat==="lean"?"候選解必須為 Lean 4 證明 term（例如 by ...），不得包含 theorem 宣告、import 或 sorry。\n":"";
      const shared=p.lanes.filter(x=>x.id!==l.id&&x.summary).map(x=>x.id+"（未驗證）: "+x.summary.slice(0,1500)).join("\n");
      return base+format+"請實際推導或實驗，紀錄失敗與可重用引理；不要聲稱已解決。提出完整候選解才填 candidate，否則 null。回傳純 JSON：{\"summary\":\"推導、引用、缺失、下一步\",\"candidate\":null}。其他組成果只是線索，不是已證定理。\n上輪摘要："+(l.summary||"").slice(0,8000)+"\n退回原因："+l.feedback.slice(0,12000)+"\n其他組摘要：\n"+shared;
    }
    if(l.phase==="review")return base+"獨立找反例、錯誤引理與循環論證，逐條核對，不得只因論述看起來合理就通過。回傳純 JSON：{\"pass\":false,\"checks\":{\"C1\":false},\"findings\":\"具體漏洞\"}。\n候選解：\n"+l.candidate;
    return base+"使用本機預先配置的獨立驗證器驗證完整候選解，模型聲稱與數值樣本不是證明。";
  }
  return {make,step,settle,prompt};
})();
