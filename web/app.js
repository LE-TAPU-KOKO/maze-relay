"use strict";
const $=id=>document.getElementById(id);
let grid="", fixture=0, who="", page="monitor", selected=null, stream=null, paused=false, pinned=false, receipts=[];
const names={hrm:"Sapient HRM",wsp:"LoopedWSP",rescue:"Verified rescue"};
const captions={monitor:["Run monitor","Inspect model assignments and verified paths as requests arrive."],experiments:["Experiments","Native Bayesian results and release evidence from Flagsmith."],arena:["1v1 arena","Run both models on the same board. Match outcomes stay outside the experiment."],evaluation:["Evaluation","Replay held-out and shifted mazes, inspect verified outcomes, and review the safety checks."],history:["Run history","Open a request to inspect its assignment, path and verification receipt."]};
function text(id,value){$(id).textContent=value??"—"}
function signal(message,up=false){text("conn",message);$("liveDot").classList.toggle("up",up)}
function notice(message=""){text("notice",message)}
async function api(path,options={}){
  const res=await fetch(path,{...options,headers:{"Content-Type":"application/json",...(options.headers||{})}});
  const data=await res.json();
  if(!res.ok)throw Error(typeof data.detail==="string"?data.detail:"Request rejected ("+res.status+")");
  return data;
}
function draw(path=[],other=[]){
  if(!grid)return;
  const n=Math.sqrt(grid.length), cell=24, split=Boolean(selected && ["arena","shadow"].includes(selected.mode) && (selected.assigned || selected.arena));
  $("stage").classList.toggle("split",split);$("rival").hidden=!split;
  const left=selected?.arena?.[0]?.model || selected?.served || selected?.assigned;
  const right=selected?.arena?.[1]?.model || selected?.shadow?.model;
  text("leftLabel",split?(names[left]||"Assigned model"):"");
  text("rightLabel",names[right]||(selected?.status==="running"?"Comparison pending":"Shadow worker"));
  function paint(c,cells,ink){
  const ctx=c.getContext("2d");
  c.width=c.height=n*cell;
  ctx.fillStyle="#29331f";ctx.fillRect(0,0,c.width,c.height);
  for(let i=0;i<grid.length;i++){
    const x=(i%n)*cell,y=Math.floor(i/n)*cell;
    ctx.fillStyle=grid[i]==="#"?"#444e3a":"#151c12";ctx.fillRect(x,y,cell,cell);
    if(/[1-9]/.test(grid[i])){ctx.fillStyle="#986842";ctx.font="15px monospace";ctx.fillText(grid[i],x+7,y+17)}
    if(grid[i]==="#"){ctx.fillStyle="#4c5741";ctx.fillRect(x,y,cell,1);ctx.fillStyle="#394330";ctx.fillRect(x,y+cell-1,cell,1)}
  }
  function route(cells,color,offset){if(cells.length<2)return;ctx.beginPath();ctx.strokeStyle=color;ctx.lineWidth=4;ctx.lineJoin=ctx.lineCap="round";cells.forEach((i,j)=>{const x=(i%n+.5)*cell+offset,y=(Math.floor(i/n)+.5)*cell+offset;j?ctx.lineTo(x,y):ctx.moveTo(x,y)});ctx.stroke()}
  route(cells,ink,0);
  for(const [ch,color] of [["S","#c5f972"],["G","#ffc178"]]){
    const i=grid.indexOf(ch);if(i<0)continue;const x=(i%n+.5)*cell,y=(Math.floor(i/n)+.5)*cell;
    ctx.save();ctx.translate(x,y);ctx.fillStyle=color;ctx.fillRect(-10,-10,20,20);ctx.fillStyle="#15200e";ctx.font="bold 15px monospace";ctx.textAlign="center";ctx.textBaseline="middle";ctx.fillText(ch,0,1);ctx.restore();
  }
  }
  paint($("maze"),path,"#c5f972");if(split)paint($("rivalMaze"),other,"#79b5fe");
  text("dim",n+" × "+n);text("endpoint",String(n-1).padStart(2,"0"));text("midpoint",Math.floor(n/2))
}
let replayFrame=0;
function inspect(r){
  cancelAnimationFrame(replayFrame);
  selected=r;grid=r.grid;
  text("who",r.identity);text("traits","member · "+r.traffic+(r.traits?.sla_ms?" · "+r.traits.sla_ms+" ms":""));text("variant",r.variant||"Bypassed");text("served",names[r.served]||r.served||"—");
  text("status",r.status);text("latency",r.ms==null?"—":Math.round(r.ms).toLocaleString()+" ms");text("steps",r.path?.length? r.path.length-1:"—");
  text("verdict",r.reason?.replaceAll("_"," ")||"Inference in progress");
  text("boardstate",(r.mode==="arena"?"Arena match":r.enrolled?"Enrolled request":"Request")+" / "+r.id.slice(0,8));
  text("fixture",r.puzzle);$("racePanel").hidden=!(r.shadow||r.arena);
  text("raceHeading",r.arena?(r.winner?"Match winner · "+(names[r.winner]||r.winner):r.winner_reason==="tie"?"Tie · equally fast verified paths":"No verified finisher"):"Shadow comparison");
  const outcomes=r.arena||(r.shadow?[{model:r.assigned,model_ms:r.model_ms,reason:r.reason,path:r.served===r.assigned?r.path:[]},r.shadow]:[]);
  $("raceRows").replaceChildren(...outcomes.map(o=>{const row=document.createElement("div");row.className="match";const a=document.createElement("strong"),b=document.createElement("code");a.textContent=names[o.model]||o.model;b.textContent=(o.reason||"pending")+" · "+(o.model_ms==null?"—":Math.round(o.model_ms)+" ms")+(o.path?.length?" · "+(o.path.length-1)+" steps":"");row.append(a,b);return row}));
  draw(r.arena?.[0]?.path||r.path||[],r.arena?.[1]?.path||r.shadow?.path||[])
}
function upsert(r){
  const i=receipts.findIndex(x=>x.id===r.id);if(i>=0)receipts[i]=r;else receipts.unshift(r);
  receipts.sort((a,b)=>b.created-a.created);receipts=receipts.slice(0,100);
  if(!paused){if((!pinned&&page==="monitor")||selected?.id===r.id)inspect(r);showRows()}
}
function showRows(){
  const list=receipts.slice(0,page==="history"?100:6);$("empty").hidden=Boolean(list.length);
  $("rows").replaceChildren(...list.map(r=>{const row=document.createElement("tr");row.tabIndex=0;
    [r.id.slice(0,8),r.mode==="arena"?"Arena":r.enrolled?r.phase.toUpperCase().split("").join("/"):"Serving",r.variant||"—",r.ms==null?"—":Math.round(r.ms)+" ms",r.reason?.replaceAll("_"," ")||r.status].forEach((v,i)=>{const td=document.createElement("td");td.textContent=v;if(i===4)td.className=r.reason==="verified"?"ok":"warn";row.append(td)});
    const open=()=>{setPage(r.mode==="arena"?"arena":"monitor");pinned=true;inspect(r)};row.onclick=open;row.onkeydown=e=>{if(e.key==="Enter")open()};return row}))
}
async function newPuzzle(next=false){if(next)fixture=(fixture+1)%1000;const q=await api("/api/puzzle/"+fixture);grid=q.grid;selected=null;pinned=true;draw();text("fixture","Maze-Hard / train "+String(fixture).padStart(4,"0"));text("boardstate","Training fixture");text("who",who||"Guest");text("traits",who?"member · clean":"—");for(const id of ["variant","served","latency","steps"])text(id,"—");text("status","Ready");text("verdict","Waiting for a completed run.");$("racePanel").hidden=true}
async function evidence(){
 const data=await api("/api/evidence"),box=$("evidence");box.replaceChildren();
 const title=document.createElement("h2");title.textContent=data.experiment?"Experiment "+data.experiment+" · "+(data.phase||"ab").toUpperCase().split("").join("/"):"Awaiting native results";box.append(title);
 const section=document.createElement("div");section.className="evgrid";
 for(const [k,v] of [["Identities",data.identities],["Chance to beat control",data.probability==null?null:(100*data.probability).toFixed(1)+"%"],["Recommendation",data.recommendation],["Operator decision",data.release?.decision==="variant"?"Promoted":data.release?.decision||"Awaiting decision"],["95% lift interval",data.ci?.every(Number.isFinite)?data.ci.map(x=>(100*x).toFixed(1)+"%").join(" to "):null],["Guardrails",data.guardrails_pass==null?null:data.guardrails_pass?"Passed":"Review"],["Excluded",data.excluded]]){
 const d=document.createElement("div"),l=document.createElement("small"),n=document.createElement("b");l.textContent=k;n.textContent=v??"—";d.append(l,n);section.append(d)}
 box.append(section);const note=document.createElement("p");note.textContent=data.summary||"The result appears after the operator refreshes the native scorecard.";box.append(note);
 for(const arm of data.arms||[]){const line=document.createElement("p");line.textContent=arm.variant+" · "+arm.exposures+" exposed · "+arm.conversions+" verified in budget · p95 "+(arm.p95_ms??"—")+" ms · "+arm.rescues+" rescues";box.append(line)}
 if(data.as_of){const t=document.createElement("small");t.textContent="Native result as of "+data.as_of;box.append(t)}
}
function node(tag,label,className=""){
 const element=document.createElement(tag);element.className=className;element.textContent=label;return element;
}
async function loadEvaluation(){
 const view=$("evalContents");
 if(!who){view.replaceChildren(node("p","Join the local event to view evaluation receipts."));return}
 const report=await api("/api/evaluation");
 if(report.status==="empty"){
   view.replaceChildren(node("p","Run python -m ops.evaluate from the operator environment to publish a report."));return;
 }
 const head=node("div","","evgrid");
 for(const [label,value] of [["Published pairs",report.receipts.length],["Experiment enrollments",report.enrolled],
     ["Model deadline",report.budget_ms+" ms"],["Safety cases",report.safety.filter(c=>c.pass).length+"/"+report.safety.length]]){
   const cell=node("div","");cell.append(node("small",label),node("b",value));head.append(cell);
 }
 const cards=node("div","","paired-grid");
 const families={held_out:"Unused held-out rows",wall_shift:"Seeded wall shift"};
 for(const [family,result] of Object.entries(report.paired)){
   const group=node("article","","paired-card");
   group.append(node("h3",families[family]||family));
   for(const [model,number] of Object.entries(result.verified)){
     group.append(node("p",(names[model]||model)+" · "+number+"/"+result.pairs+" verified · "+result.match_wins[model]+" match wins"));
   }
   group.append(node("small",result.joint_verified+" jointly verified · paired latency change "+
     (result.paired_latency_delta_ms??"unavailable")+" ms"));
   cards.append(group);
 }
 const list=node("div","","eval-matches");
 list.append(node("h3","Replay a recorded pair"));
 report.receipts.forEach(match=>{
   const item=node("button",(families[match.family]||match.family)+" / row "+match.row+" · "+
      (names[match.winner]||match.winner||match.winner_reason),"eval-match");
   item.onclick=async()=>{
     try{const run=await api("/api/runs/"+match.request);setPage("arena");pinned=true;inspect(run)}
     catch(error){notice(error.message)}
   };
   list.append(item);
 });
 const safeguards=node("div","","eval-guards");
 safeguards.append(node("h3","Safety checks"));
 report.safety.forEach(check=>safeguards.append(node("p",check.case.replaceAll("_"," ")+" · HTTP "+check.status+
   " · "+(check.pass?"Passed":"Review"),check.pass?"ok":"warn")));
 view.replaceChildren(head,cards,safeguards,list);
}
$("refreshEval").onclick=()=>loadEvaluation().catch(e=>notice(e.message));
function setPage(key){page=key;history.replaceState(null,"","#"+key);document.querySelectorAll(".nav").forEach(n=>n.classList.toggle("active",n.dataset.page===key));text("title",captions[key][0]);text("breadcrumb",captions[key][0]);text("sub",captions[key][1]);$("monitorPage").hidden=!["monitor","arena"].includes(key);$("experimentPage").hidden=key!=="experiments";$("evaluationPage").hidden=key!=="evaluation";$("activity").hidden=["experiments","evaluation"].includes(key);$("run").hidden=!["monitor","arena"].includes(key);$("mode").value=key==="arena"?"arena":"shadow";budgetView();text("activityTitle",key==="history"?"All recent requests":"Recent activity");$("run").lastChild.textContent=key==="arena"?" Start match":" Run maze";if(key==="experiments")evidence().catch(e=>notice(e.message));if(key==="evaluation")loadEvaluation().catch(e=>notice(e.message));showRows()}
function modal(title,content){text("modalTitle",title);$("modalBody").replaceChildren(...content);$("modal").showModal()}
function btn(name,fn){const b=document.createElement("button");b.className="primary";b.textContent=name;b.onclick=fn;return b}
async function connect(invite=""){
 const q=await api("/api/join",{method:"POST",body:JSON.stringify({invite})});who=q.identity;text("who",who);
 stream?.close();stream=new EventSource("/api/stream");stream.onopen=()=>signal("Stream live",true);stream.onerror=()=>signal("Reconnecting");
 stream.onmessage=e=>upsert(JSON.parse(e.data));
 receipts=await api("/api/runs");showRows();if(receipts.length&&!pinned)inspect(receipts[0]);if(page==="evaluation")await loadEvaluation();notice();
}
function credentials(){const p=document.createElement("p");p.textContent=who?"This browser is registered as "+who+".":"Enter the invitation issued by the event operator.";const input=document.createElement("input");input.placeholder="Event invitation";input.type="password";modal("Participant access",who?[p]:[p,input,btn("Join event",async()=>{try{await connect(input.value);$("modal").close()}catch(e){notice(e.message)}})])}
$("replayPath").onclick=()=>{
  const r=selected;if(!r)return;
  cancelAnimationFrame(replayFrame);
  const a=r.arena?.[0]?.path||r.path||[],b=r.arena?.[1]?.path||r.shadow?.path||[];
  const start=performance.now(),duration=window.matchMedia("(prefers-reduced-motion: reduce)").matches?0:2400;
  const frame=now=>{if(selected!==r)return;const fraction=duration?Math.min(1,(now-start)/duration):1;
    draw(a.slice(0,Math.ceil(a.length*fraction)),b.slice(0,Math.ceil(b.length*fraction)));
    if(fraction<1)replayFrame=requestAnimationFrame(frame)};
  replayFrame=requestAnimationFrame(frame);
};
function budgetView(){const arena=$("mode").value==="arena";$("sla").disabled=arena;text("budget",arena?"90 s / model":Number($("sla").value)/1000+" s")}
$("mode").onchange=budgetView;$("sla").onchange=budgetView;
$("account").onclick=credentials;
$("run").onclick=async()=>{if(!who){credentials();return}const b=$("run");b.disabled=true;pinned=true;notice("Running "+($("mode").value==="arena"?"both competitors":"assigned inference")+"…");try{
 const q=await api("/api/solve",{method:"POST",body:JSON.stringify({request_id:crypto.randomUUID(),grid,mode:$("mode").value,sla_ms:Number($("sla").value)})});inspect(q);upsert(q);notice()
 }catch(e){notice(e.message)}finally{b.disabled=false}};
$("newBoard").onclick=()=>newPuzzle(true).catch(e=>notice(e.message));
$("follow").onclick=()=>{paused=!paused;text("follow",paused?"Resume feed":"Pause feed");if(!paused){pinned=false;showRows();if(receipts[0])inspect(receipts[0])}};
$("expand").onclick=()=>document.querySelector(".board").classList.toggle("fullscreen");document.addEventListener("keydown",e=>{if(e.key==="Escape")document.querySelector(".board").classList.remove("fullscreen")});
$("edit").onclick=()=>{const p=document.createElement("p");p.textContent="Use # walls, spaces, one S and one G. Terrain costs 1–9 use the least-cost fallback. The models accept 30 × 30 unweighted grids.";const a=document.createElement("textarea");a.spellcheck=false;const n=Math.sqrt(grid.length);a.value=grid.match(new RegExp(".{"+n+"}","g")).join("\n");modal("Custom maze",[p,a,btn("Use this maze",()=>{const rows=a.value.replace(/\r/g,"").replace(/\n$/,"").split("\n");if(rows.length<3||rows.length>40||rows.some(x=>x.length!==rows.length)||/[^# SG1-9]/.test(rows.join(""))||rows.join("").split("S").length!==2||rows.join("").split("G").length!==2){p.textContent="Enter a valid square grid (3–40) with one S and one G.";return}grid=rows.join("");pinned=true;selected=null;draw();text("boardstate","Custom input");text("fixture","Participant grid");$("modal").close()})])};
document.querySelectorAll(".nav").forEach(n=>n.onclick=()=>setPage(n.dataset.page));
(async()=>{try{const health=await api("/api/health");text("budget",health.deadline_s+" s");if(health.dashboard_url)$("flaglink").href=health.dashboard_url;await newPuzzle();pinned=false;setPage(captions[location.hash.slice(1)]?location.hash.slice(1):"monitor");await connect()}catch(e){signal("Access required");notice(e.message)}})();
