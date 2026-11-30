import React, { useEffect, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { describe, millis, read } from "./data.js";
import { Maze, Playback } from "./visuals.jsx";

const NAMES={hrm:"Sapient HRM",wsp:"LoopedWSP",wsp128:"LoopedWSP 128",rescue:"Verified fallback"};
const modelName=value=>NAMES[value] ?? value ?? "Pending";
const PROFILES={standard:"Standard",strict:"Strict SLA",shifted:"Shifted input"};

function HotSwapReceipt() {
  const [proof,setProof]=useState(null);
  const [picked,pick]=useState(0);
  useEffect(()=>{
    let mounted=true;
    read("/data/eval/arena-hot-swap.json").then(data=>{if(mounted) setProof(data);}).catch(()=>{});
    return ()=>{mounted=false;};
  },[]);
  if(!proof) return null;
  const state=proof.states[picked];
  const phases=["Before change","Flag disabled","Flag restored"];
  return <div className="hot-swap">
    <div className="section-head"><div><h3>Same-process Arena drill</h3><p>{proof.source}</p></div>
      <a href="/data/eval/arena-hot-swap.json">Read proof ↗</a></div>
    <div className="actions" aria-label="Recorded flag change">{phases.map((phase,i)=><button key={phase} aria-pressed={picked===i} onClick={()=>pick(i)}>{phase}</button>)}</div>
    <div className="pipeline" aria-live="polite"><div><small>NATIVE FLAG</small><b>{proof.flag}</b></div>
      <div><small>EFFECTIVE POLICY</small><b>{state.arena ? "Open · "+millis(state.arena.budget_ms) : "Closed"}</b></div>
      <div><small>PROCESS</small><b>{proof.same_boot ? "Same boot" : "Changed boot"}</b></div></div>
  </div>;
}

async function request(path, body) {
  const response=await fetch(path,{
    method:body ? "POST" : "GET",
    headers:body ? {"Content-Type":"application/json"} : {},
    body:body ? JSON.stringify(body) : undefined,
    signal:AbortSignal.timeout(body ? 96_000 : 6500)
  });
  const data=await response.json();
  if(!response.ok) throw Error(typeof data.detail==="string" ? data.detail : "The relay could not complete this request.");
  return data;
}

export function RoutingLab({available, participant, consoleUrl, dashboardUrl, join}) {
  const [events,setEvents]=useState([]);
  const [error,setError]=useState("");
  const [last,setLast]=useState(null);
  const [examples,setExamples]=useState([]);
  const [index,pick]=useState(0);
  useEffect(()=>{
    let active=true;
    read("/data/lab.json").then(data=>{if(active) setExamples(data.runs ?? []);}).catch(()=>{});
    return ()=>{active=false;};
  },[]);
  useEffect(()=>{
    if(!available || !participant) return;
    let current=true,busy=false,previous=null;
    async function refresh() {
      if(busy || document.hidden) return;
      busy=true;
      try {
        const data=await request("/api/runtime/policy");
        if(!current) return;
        setLast(data.checked_at);
        setError("");
        const signature=JSON.stringify([data.boot,data.profiles,data.arena]);
        if(signature!==previous) {
          previous=signature;
          setEvents(items=>[data,...items].slice(0,8));
        }
      } catch(failure) {
        if(current) setError(failure.message);
      } finally {busy=false;}
    }
    void refresh();
    const timer=setInterval(refresh,6000);
    document.addEventListener("visibilitychange",refresh);
    return ()=>{current=false;clearInterval(timer);document.removeEventListener("visibilitychange",refresh);};
  },[available,participant]);
  const current=events[0];
  const previous=events[1];
  const sample=examples[index];
  const degraded=current && Object.values(current.profiles).some(lane=>["platform_unavailable","policy_lookup_deadline"].includes(lane.reason));
  return <section className="card runtime-lab">
    <header className="section-head"><div><div className="eyebrow">Runtime decision</div><h2>Routing Lab</h2>
      <p>See how Flagsmith changes the route and match rules while the relay stays running.</p></div>
      <span className={"status "+(error || degraded ? "amber" : current ? "green" : "")}>
        {error ? "Readback delayed" : degraded ? "Policy degraded" : current ? "Live SDK readback" : "Recorded probes"}</span></header>
    {available && !participant && join}
    {error && <p className="notice" role="status">{error}</p>}
    {current ? <>
      <div className="policy-rows" aria-label="Effective policies">
        {Object.entries(current.profiles).map(([key,lane])=>{
          const changed=previous && JSON.stringify(lane)!==JSON.stringify(previous.profiles[key]);
          return <motion.article layout key={key} className="lane">
            <div className="section-head"><h3>{PROFILES[key]}</h3><small>{lane.sla_ms.toLocaleString()} ms</small></div>
            <AnimatePresence mode="wait"><motion.strong key={lane.route} initial={{opacity:0,y:5}} animate={{opacity:1,y:0}} exit={{opacity:0,y:-5}}>
              {modelName(lane.route)}</motion.strong></AnimatePresence>
            <p>{describe(lane.reason)}{lane.variant && " · "+describe(lane.variant)}</p>
            {changed && <small className="green">Changed since previous readback</small>}
          </motion.article>;
        })}
      </div>
      <div className="pipeline"><div><small>RELAY BOOT</small><b>{current.boot}</b></div>
        <div><small>ARENA POLICY</small><b>{current.arena ? millis(current.arena.budget_ms)+" · "+current.arena.models.map(modelName).join(", ") : "Closed"}</b></div>
        <div><small>LAST CHECKED</small><b>{new Date(last*1000).toLocaleTimeString()}</b></div></div>
      {events.length>1 && <ol className="policy-history" aria-label="Observed changes">{events.slice(0,5).map((item,i)=><li key={item.checked_at}>
        <time>{new Date(item.checked_at*1000).toLocaleTimeString()}</time><span>{i===0 ? "Current" : "Previous"}</span>
        <span>{Object.values(item.profiles).map(row=>modelName(row.route)).join(" / ")}</span>
        <span>{item.arena ? "Arena open · "+millis(item.arena.budget_ms) : "Arena closed"}</span>
        {events[i+1]?.boot===item.boot && <span className="status">Same process boot</span>}
      </li>)}</ol>}
      <p>Read-only probe identities. These checks create zero experiment exposures.</p>
    </> : sample && <div className="drill-grid">
      <div className="case-list">{examples.map((item,position)=><button key={position} aria-pressed={index===position}
        onClick={()=>pick(position)}>{item.profile}<span>{describe(item.reason)}</span></button>)}</div>
      <motion.article key={sample.profile} className="lane" initial={{opacity:0}} animate={{opacity:1}}>
        <h3>{sample.profile}</h3><div className="pipeline">
          <div><small>ASSIGNED</small><b>{modelName(sample.assigned)}</b></div>
          <div><small>SERVED</small><b>{modelName(sample.served)}</b></div>
          <div><small>REQUEST LATENCY</small><b>{millis(sample.ms)}</b></div>
        </div><p>Recorded Flagsmith and relay readback</p>
      </motion.article>
    </div>}
    <HotSwapReceipt/>
    <div className="actions">{dashboardUrl && <a href={dashboardUrl}>Open native Flagsmith ↗</a>}
      {consoleUrl && <a href={consoleUrl}>Review a study change ↗</a>}<a href="#view=monitor">{available ? "Run a serving probe" : "View recorded traffic"} ↗</a></div>
  </section>;
}

function RunResult({run}) {
  const lanes=run.arena ?? (run.grid ? [{model:run.served,reason:run.reason,path:run.path,model_ms:run.ms,iterations:run.iterations}, ...(run.shadow ? [run.shadow]:[])] : []);
  return <article className="run-result">
    <div className="pipeline"><div><small>REQUEST</small><b>{run.puzzle ?? "Pending"}</b></div>
      <div><small>ASSIGNED / SERVED</small><b>{modelName(run.assigned)} / {modelName(run.served)}</b></div>
      <div><small>VARIANT</small><b>{describe(run.variant)}</b></div>
      <div><small>{run.arena ? "WINNER" : "RELAY BOOT"}</small><b>{run.arena ? modelName(run.winner) : run.boot ?? "—"}</b></div></div>
    {lanes.some(lane=>lane.path?.length>0) && <Playback key={run.id}>{position=>lanes.map((lane,index)=><div className="lane" key={index}>
      <div className="section-head"><b>{modelName(lane.model)}</b><span>{describe(lane.reason)}</span></div>
      <Maze grid={run.grid} output={lane.path} progress={position}/>
      <footer>{millis(lane.model_ms)} · {lane.iterations ?? "—"} steps</footer>
    </div>)}</Playback>}
  </article>;
}

export function LiveRequests({participant, join, arena=false}) {
  const [rules,setRules]=useState(null);
  const [choices,setChoices]=useState([]);
  const [runs,setRuns]=useState([]);
  const [selected,select]=useState("");
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  const [source,setSource]=useState("Connecting");
  const [fixture,setFixture]=useState("0");

  useEffect(()=>{
    if(!participant || !arena) return;
    let current=true,busy=false;
    async function update() {
      if(busy || document.hidden) return;
      busy=true;
      try {
        const value=await request("/api/arena/rules");
        if(!current) return;
        setRules(value);
        setError("");
        setChoices(prior=>prior.length===2 && prior.every(id=>value.models?.some(model=>model.id===id)) ?
          prior : value.models?.slice(0,2).map(model=>model.id) ?? []);
      } catch (failure) {
        if(current) {setError(failure.message);setRules(null);}
      } finally {busy=false;}
    }
    void update();
    const timer=setInterval(update,6000);
    return ()=>{current=false;clearInterval(timer);};
  },[participant,arena]);

  useEffect(()=>{
    if(!participant || arena) return;
    let current=true;
    function remember(row) {
      setRuns(list=>[row,...list.filter(item=>item.id!==row.id)].slice(0,30));
    }
    request("/api/runs").then(rows=>{if(current) setRuns(prior=>[...prior,...rows.filter(row=>!prior.some(item=>item.id===row.id))].slice(0,30));}).catch(()=>{});
    const feed=new EventSource("/api/stream");
    feed.onopen=()=>setSource("Live receipt stream");
    feed.onerror=()=>setSource("Reconnecting");
    feed.onmessage=event=>{try {remember(JSON.parse(event.data));} catch {}};
    return ()=>{current=false;feed.close();};
  },[participant,arena]);

  async function run(event) {
    event.preventDefault();
    const form=new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      const board=arena ? await request("/api/arena/board?"+new URLSearchParams({seed:form.get("seed"),profile:form.get("profile")}))
        : fixture==="weighted" ? {grid:"S9G   ###"} : fixture==="custom" ? {grid:form.get("custom")} : await request("/api/puzzle/"+fixture);
      const spec=arena ? {mode:"arena",arena_models:choices} : {mode:form.get("mode"),sla_ms:Number(form.get("sla"))};
      const result=await request("/api/solve",{request_id:crypto.randomUUID(),grid:board.grid,...spec});
      setRuns(list=>[result,...list.filter(item=>item.id!==result.id)].slice(0,30));
      select(result.id);
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  const shown=runs.find(row=>row.id===selected) ?? runs[0];
  return <section className="card runtime-lab">
    <header className="section-head"><div><h2>{arena ? "Live match" : "Serve a request"}</h2>
      <p>{arena ? "Select two models from the current Flagsmith roster." : "Send a real maze through the serving policy and inspect its receipt."}</p></div>
      {participant && <span className="status">{arena ? (rules?.enabled ? millis(rules.budget_ms)+" match budget" : "Waiting for match policy") : source}</span>}</header>
    {!participant ? join : <>
      <form className="runtime-form" onSubmit={run}>
        {arena ? <>
          <label>Board seed<input name="seed" type="number" required min="0" max="2147483647" defaultValue="74019"/></label>
          <label>Board profile<select name="profile"><option value="long">Long path</option><option value="short">Short path</option></select></label>
          {choices.map((value,index)=><label key={index}>Live model {index+1}<select value={value} onChange={event=>setChoices(
            old=>old.map((id,i)=>i===index ? event.target.value : id))}>
            {rules?.models?.map(model=><option key={model.id} value={model.id} disabled={model.id===choices[1-index]}>{model.label}</option>)}
          </select></label>)}
        </> : <>
          <label>Fixture<select value={fixture} onChange={event=>setFixture(event.target.value)}>
            <option value="0">Maze-Hard 0</option><option value="1">Maze-Hard 1</option><option value="weighted">Weighted input</option><option value="custom">Custom board</option></select></label>
          <label>Latency budget<select name="sla"><option value="20000">Standard · 20 s</option><option value="1499">Strict · 1.499 s</option></select></label>
          <label>Execution<select name="mode"><option value="serve">Serving</option><option value="shadow">Serving + shadow</option></select></label>
          {fixture==="custom" && <label className="custom-fixture">Square maze using S, G, walls (#) and spaces<textarea name="custom" rows="5" maxLength="1800" required/></label>}
        </>}
        <button className="primary" disabled={busy || (arena && (!rules?.enabled || choices.length!==2))}>{busy ? "Waiting for receipt…" : arena ? "Start live match" : "Dispatch request"}</button>
      </form>
      {arena && rules && !rules.enabled && <p role="status">Flagsmith has closed the match lane. {describe(rules.reason)}.</p>}
      {error && <p className="notice" role="status">{error}</p>}
      {runs.length>1 && <label className="select run-picker">Recent receipt<select value={shown.id} onChange={event=>select(event.target.value)}>
        {runs.map(row=><option key={row.id} value={row.id}>{(row.puzzle ?? row.id)+" · "+describe(row.status)}</option>)}</select></label>}
      {shown && <RunResult run={shown}/>}
    </>}
  </section>;
}
