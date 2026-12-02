"use strict";
const fs=require("node:fs"),crypto=require("node:crypto"),{spawnSync}=require("node:child_process"),{prepare,validate}=require("./lean-core.cjs");
function main(){
  const config=JSON.parse(fs.readFileSync(process.argv[2]||process.env.LEAN_VERIFY_CONFIG,"utf8"));
  const input=JSON.parse(fs.readFileSync(0,"utf8")),source=prepare(config,input);
  const name="harness-lean-"+crypto.randomBytes(8).toString("hex"),docker=config.docker||"docker";
  const timeout=Math.min(180000,Math.max(1000,Number(config.timeoutMs)||120000));
  let result;
  try{
    result=spawnSync(docker,["run","--rm","--pull=never","--name",name,"--network","none","--read-only","--cap-drop","ALL","--security-opt","no-new-privileges","--pids-limit","128","--memory","2g","--cpus","2","--user","65534:65534","--tmpfs","/tmp:rw,nosuid,nodev,size=128m","-e","HOME=/tmp","-i","--entrypoint","/bin/sh",config.image,"-c","cat > /tmp/HarnessProof.lean && lean /tmp/HarnessProof.lean"],{input:source,encoding:"utf8",timeout,maxBuffer:1024*1024,windowsHide:true});
    const log=(result.stdout||"")+"\n"+(result.stderr||"");
    if(result.error)throw result.error;
    const passed=validate(log,result.status);
    return {passed,evidence:"Pinned image: "+config.image+"\nSource SHA256: "+crypto.createHash("sha256").update(source).digest("hex")+"\nExit: "+result.status+"\n"+log.slice(0,90000)};
  }finally{if(!result||result.error||result.status===null)spawnSync(docker,["rm","-f",name],{timeout:10000,stdio:"ignore",windowsHide:true})}
}
try{console.log(JSON.stringify(main()))}catch(e){console.log(JSON.stringify({passed:false,evidence:"Lean verifier blocked: "+String(e.message).slice(0,3000)}))}
