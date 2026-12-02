"use strict";
const test=function leanTests(C){
 let n=0;const check=(v,m)=>{if(!v)throw Error(m);n++};
 const config={goal:"1+1=2",statement:"(1 : Nat) + 1 = 2",criteria:["Proof"],image:"sha256:"+"a".repeat(64)},input={goal:config.goal,criteria:[{label:"Proof"}],candidateFormat:"lean",candidate:"by decide"};
 check(C.prepare(config,input).includes("theorem harnessVerified : ((1 : Nat) + 1 = 2) :="),"fixed target");
 for(const bad of [{...input,candidate:"by sorry"},{...input,goal:"other goal"},{...input,candidate:"by\n  run_tac pure ()"}]){let fail=false;try{C.prepare(config,bad)}catch{fail=true}check(fail,"reject invalid input")}
 check(C.validate("'harnessVerified' does not depend on any axioms",0),"no axiom");
 check(C.validate("'harnessVerified' depends on axioms: [propext, Classical.choice, Quot.sound]",0),"standard axiom");
 check(!C.validate("'harnessVerified' depends on axioms: [sorryAx]",0),"reject sorry");
 check(!C.validate("'harnessVerified' depends on axioms: [newAxiom]",0),"reject extra axiom");
 check(!C.validate("'harnessVerified' does not depend on any axioms",1),"exit status");
 check(!C.validate("proof complete",0),"missing independent evidence");
 return n;
};
console.log("PASS "+test(require("./lean-core.cjs"))+" Lean protocol checks");
