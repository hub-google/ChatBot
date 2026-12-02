const {make,step}=require('./engine.cjs');
const assert=(x,m)=>{if(!x)throw Error(m)};
function tests(make,step){
 const j=make({goal:"XTANK",criteria:["三張地圖","功能測試"],worker:"GPT",reviewer:"Gemini",maxRounds:4,demo:true});
 let a=step(j,"work","已完成全部"); assert(a.phase==="verify"&&a.status!=="done","worker cannot finish");
 a=step(a,"verify",{passed:false,evidence:"test failed"}); assert(a.phase==="review","verify failure still review");
 a=step(a,"review",{pass:true,checks:{"C1":true,"C2":true},findings:""}); assert(a.phase==="work"&&a.round===2,"failed test cannot pass");
 a=step(a,"work","fixed");a=step(a,"verify",{passed:true,evidence:"test log"});a=step(a,"review",{pass:true,checks:{"C1":true},findings:"missing C2"});assert(a.phase==="work"&&a.round===3,"all criteria required");
 a=step(a,"work","fixed again");a=step(a,"verify",{passed:true,evidence:"test log"});a=step(a,"review",{pass:true,checks:{"C1":true,"C2":true},findings:""});assert(a.status==="done"&&a.demo,"valid pass is demo only");
 let b=make({goal:"test",criteria:["A"],worker:"GPT",reviewer:"GPT",maxRounds:1});b=step(b,"work","done");b=step(b,"verify",{passed:false,evidence:"failed"});b=step(b,"review",{pass:false,checks:{C1:false},findings:"bad"});assert(b.status==="blocked"&&b.round===1,"round limit");
 let caught=false;try{step(j,"review",{})}catch{caught=true}assert(caught,"wrong phase rejected");
 caught=false;try{make({goal:"x",criteria:[],worker:"GPT",reviewer:"GPT"})}catch{caught=true}assert(caught,"criteria required");
 return 7;
}
console.log('PASS '+tests(make,step)+' core checks');
