"use strict";
module.exports=(function leanCore(){
 const standard=new Set(["propext","Classical.choice","Quot.sound"]);
 function prepare(config,input){
   if(!config||typeof config.goal!=="string"||!config.goal.trim()||typeof config.statement!=="string"||!config.statement.trim()||config.statement.length>20000)throw Error("Missing trusted Lean target");
   if(!Array.isArray(config.criteria)||!config.criteria.length||config.criteria.some(x=>typeof x!=="string"))throw Error("Pin the trusted criteria");
   if(!/^sha256:[a-f0-9]{64}$|^[a-zA-Z0-9._/:+-]+@sha256:[a-f0-9]{64}$/.test(config.image||""))throw Error("Pin trusted Docker image by digest or image ID");
   if(input.goal!==config.goal||input.candidateFormat!=="lean"||JSON.stringify(input.criteria?.map(x=>x.label))!==JSON.stringify(config.criteria))throw Error("Target or criteria mismatch");
   const imports=config.imports??["Mathlib"];
   if(!Array.isArray(imports)||!imports.length||imports.some(x=>typeof x!=="string"||!/^[A-Za-z][A-Za-z0-9_.]*$/.test(x)))throw Error("Invalid trusted imports");
   const candidate=input.candidate;
   if(typeof candidate!=="string"||!candidate.trim()||candidate.length>250000)throw Error("Missing Lean term");
   // Defense in depth, not a general Lean parser or hostile-code security boundary.
   if(/(?:\b(?:sorry|admit|axiom|unsafe|run_tac|elab|macro|initialize|native_decide|set_option|import|theorem|def|opaque|namespace|end|universe|variable|section|attribute|syntax|command|termination_by)\b|#|\/-|\u0000)/u.test(candidate))throw Error("Only a restricted proof term is accepted");
   return imports.map(x=>"import "+x).join("\n")+"\nset_option warningAsError true\nset_option maxHeartbeats 5000000\n"+"theorem harnessVerified : ("+config.statement+") :=\n"+candidate.trim().split(/\r?\n/).map(x=>"  "+x).join("\n")+"\n#print axioms harnessVerified\n";
 }
 function validate(log,status){
   if(status!==0||typeof log!=="string"||/\b(?:error|warning):/i.test(log))return false;
   const matches=log.split(/\r?\n/).filter(s=>/^'harnessVerified' (?:does not depend on any axioms|depends on axioms: \[.*\])$/.test(s.trim()));
   if(matches.length!==1)return false;
   const match=matches[0].trim().match(/depends on axioms: \[(.*)\]$/);
   return !match||match[1].split(",").map(x=>x.trim()).filter(Boolean).every(x=>standard.has(x));
 }
 return {prepare,validate};
})();
