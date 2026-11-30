import React, { useEffect, useLayoutEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { AnimatePresence, LayoutGroup, MotionConfig, motion } from "motion/react";
import { datasets, describe, millis, percent, read, scoreRows } from "./data.js";
import { Output, Playback, Tube } from "./visuals.jsx";
import { ReceiptLedger } from "./receipt-ledger.jsx";
import { Explore } from "./explore.jsx";
import { LiveRequests, RoutingLab } from "./runtime-lab.jsx";
import { Research } from "./research.jsx";
import "./style.css";

const NAV = [
  ["explore","Explore"],["studio","Task Studio"],["benchmark","Benchmarks"],["arena","Arena"],
  ["monitor","Run Monitor"],["control","Flagsmith Control"],["research","Research"]
];
const legacy={overview:"explore",monitor:"monitor",history:"monitor",arena:"arena",experiments:"control",experiment:"control",evaluation:"benchmark",research:"research"};
const params = () => {
  const hash=location.hash.slice(1);
  if(hash.includes("=")) return new URLSearchParams(hash);
  const [target,selection,position]=hash.split("/");
  const view=legacy[target] ?? "explore";
  const next=new URLSearchParams({view});
  if(selection && ["benchmark","arena"].includes(view)) next.set("edition",selection);
  if(view==="arena" && /^\d+$/.test(position ?? "")) next.set("case","case-"+position);
  if(view==="control" && selection) next.set("study",selection);
  return next;
};
const go = (page, edition, selected, offset=0) => {
  const next = new URLSearchParams({view:page});
  if (edition) next.set("edition",edition);
  if (selected) next.set("case",selected);
  if (offset) next.set("offset",String(offset));
  location.hash = next.toString();
};

function useReport(path, interval) {
  const [value,set] = useState({data:null,error:null});
  useEffect(() => {
    let current=true;
    set({data:null,error:null});
    const update=()=>read(path).then(data => current && set({data,error:null}))
      .catch(error => current && set({data:null,error:error.message}));
    if(path) void update();
    const timer=path && interval ? setInterval(update,interval) : undefined;
    return () => {current=false;clearInterval(timer);};
  },[path,interval]);
  return value;
}

function PageHead({kicker, title, copy, children}) {
  return <header className="page-head"><div><div className="eyebrow">{kicker}</div><h1>{title}</h1><p>{copy}</p></div>{children}</header>;
}

function JoinRelay({onJoin}) {
  const [status,setStatus]=useState("");
  const [busy,setBusy]=useState(false);
  async function enter(event) {
    event.preventDefault();
    const invite=new FormData(event.currentTarget).get("invite");
    setBusy(true);
    setStatus("");
    try {
      const result=await fetch("/api/join",{method:"POST",headers:{"Content-Type":"application/json"},
        body:JSON.stringify({invite}),signal:AbortSignal.timeout(6500)});
      if (!result.ok) throw Error((await result.json()).detail || "Could not join this relay.");
      onJoin();
    } catch (error) {setStatus(error.message);}
    finally {setBusy(false);}
  }
  return <form className="card relay-join" onSubmit={enter}>
    <div><h2>Join the local relay</h2><p>Open local editions, run inference and inspect live routing.</p></div>
    <label>Invitation, if configured<input name="invite" type="password" maxLength="180" autoComplete="off"/></label>
    <button type="submit" disabled={busy}>{busy ? "Joining…" : "Join relay"}</button>
    {status && <p role="status">{status}</p>}
  </form>;
}

function Workspace({kind,edition,id,editions,pageOffset,live}) {
  const selected = editions.find(item => item.id===edition) ?? editions[0];
  const size=20;
  const requestedOffset=/^\d{1,4}$/.test(pageOffset ?? "") ? size*Math.floor(Number(pageOffset)/size) : 0;
  const reportPath=selected.seal ? `/api/eval/editions/${selected.seal}/cases?offset=${requestedOffset}` : `/data/eval/${selected.id}.json`;
  const {data,error} = useReport(reportPath, selected.seal ? 6000 : undefined);
  const [search,query] = useState("");
  const [failure,setFailure] = useState(false);
  const [modelPair, setPair] = useState([]);
  useEffect(() => {query("");setFailure(false);setPair([]);},[selected.id]);
  const failures=new Set(data?.receipts.filter(row=>row.result && !row.result.verified).map(row=>row.result.case));
  const matching=data?.cases.filter(item=>item.id.includes(search.toLowerCase()) && (!failure || failures.has(item.id))) ?? [];
  const paged=Boolean(selected.seal || matching.length > 60 || (requestedOffset && data?.total > 60));
  const lastPage=Math.max(0,Math.ceil(matching.length/size)-1);
  const selectedPosition=pageOffset ? -1 : matching.findIndex(item=>item.id===id);
  const linkedOffset=selectedPosition<0 ? requestedOffset : size*Math.floor(selectedPosition/size);
  const offset=selected.seal ? requestedOffset : paged ? Math.min(linkedOffset,size*lastPage) : 0;
  const cases=paged && !selected.seal ? matching.slice(offset,offset+size) : matching;
  const active = cases.find(item => item.id===id) ?? cases[0];
  const caseRows = data?.receipts.filter(row => row.result?.case===active?.id) ?? [];
  const scores = data ? scoreRows(data) : [];
  const choices = modelPair.length ? modelPair : scores.slice(0,2).map(row => row.id);
  const displayed = kind === "arena" ? choices.map(key => caseRows.find(row => row.model === key)).filter(Boolean) : caseRows;
  const canonical=scores.some(row=>row.canonical_exact!==undefined);
  const measuresIterations=scores.some(row=>row.median_iterations!==undefined);
  const pageCount=Math.ceil((selected.seal ? data?.total ?? 0 : matching.length)/size);
  return <>
    <PageHead kicker={kind==="arena" ? "SYNCHRONIZED OUTPUT REPLAY" : "SEALED MODEL EVALUATION"} title={kind==="arena" ? "Arena" : "Benchmarks"}
      copy={kind==="arena" ? "Select a case and inspect both recorded model outputs on the same timeline." : "Every model sees the same input. Scores come from the task verifier and include measured failures."}>
      <label className="select">Edition<select aria-label="Benchmark edition" value={selected.id}
        onChange={event => go(kind,event.target.value)}>{editions.map(item=><option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
    </PageHead>
    {error && <div className="notice" role="status">{error} Choose another published edition above.</div>}
    {kind==="arena" && live}
    {!data && !error && <p role="status">Loading sealed edition…</p>}
    {data && <LayoutGroup>
      {data.source?.provenance === "notebook-reported-adapters-and-timings" && <section className="card research-feature">
        <div className="section-head"><div><h2>Verified notebook receipts</h2>
          {data.source.execution==="kaggle-private-notebook" && <p>Executed in a private Kaggle Notebook and verified after download.</p>}
          <p>Maze Relay checked predictions against the sealed task. Adapter identity and timing come from the notebook. This run generated zero native exposures.</p>
          {data.source.mode==="head-to-head" && <p>Both verified on {data.source.duels["both-verified"] ?? 0} cases · Neither verified on {data.source.duels["neither-verified"] ?? 0} cases</p>}
        </div><a href="https://github.com/LE-TAPU-KOKO/maze-relay/tree/main/integrations/kaggle">Set up a notebook ↗</a></div>
      </section>}
      {kind==="benchmark" && <section className="card leaderboard">
        <div className="section-head"><div><h2>{selected.name}</h2><p>{data.total} shared inputs · {data.counts.complete ?? 0} completed model runs</p></div>
          <a href={reportPath}>Evidence JSON ↗</a></div>
        {selected.seal && <div className="control-status" aria-label="Worker queue">
          {[["Queued","queued"],["Running","running"],["Completed","complete"]].map(([label,key])=>
            <div key={key}><small>{label}</small><b>{data.counts[key] ?? 0}</b></div>)}
        </div>}
        <div className="scroll"><table aria-label="Benchmark model scores"><thead><tr><th scope="col">Model revision</th><th scope="col">Verified</th>{canonical && <th scope="col">Canonical exact</th>}
          {measuresIterations && <th scope="col">Median iterations</th>}<th scope="col">{selected.timing ?? "Request p95"}</th><th scope="col">Source</th></tr></thead>
        <tbody>{scores.map(row=><motion.tr layout key={row.id}><td><b>{row.label}</b><small>{row.revision}</small></td>
          <td><div className="score"><b>{row.verified} / {row.total}</b><Tube percentage={row.total ? row.verified/row.total : 0}/></div></td>
          {canonical && <td>{row.canonical_exact===undefined ? "—" : row.canonical_exact+" / "+row.total}</td>}
          {measuresIterations && <td>{row.median_iterations ?? "—"}</td>}
          <td>{millis(row.p95)}</td><td>{row.source.startsWith("https://")?<a href={row.source}>Artifact ↗</a>:"Reference"}</td></motion.tr>)}</tbody></table></div>
        {selected.compute && <p>{selected.compute} Request latency includes worker effects.</p>}
        <div className="seal"><code>{data.seal}</code> Immutable edition fingerprint</div>
      </section>}
      <div className="comparison">
        <aside className="card case-shelf"><div className="section-head"><h2>Cases</h2><small>{selected.seal ? cases.length : matching.length}</small></div>
          <label><span>Find case</span><input placeholder="Case ID" value={search} onChange={event=>query(event.target.value)}/></label>
          <label className="check"><input type="checkbox" checked={failure} onChange={event=>setFailure(event.target.checked)}/> Show failures</label>
          {paged && pageCount>1 && <label className="select">Case page<select aria-label="Case page" value={offset}
            onChange={e=>go(kind,selected.id,null,Number(e.target.value))}>
              {Array.from({length:pageCount},(_,index)=><option key={index} value={index*size}>Page {index+1}</option>)}
            </select></label>}
          <div className="case-list">{cases.map(item => <button key={item.id} aria-pressed={item.id===active?.id}
            onClick={() => go(kind,selected.id,item.id,offset)}>{item.id}<span>↗</span></button>)}</div>
        </aside>
        <section className="card compare-main">
          <div className="section-head"><div><div className="eyebrow">{describe(active?.group)}</div><h2>{active?.id ?? "No case selected"}</h2></div>
          {kind==="benchmark" && <button onClick={() => go("arena",selected.id,active?.id,offset)}>Replay in Arena ↗</button>}</div>
          {kind==="arena" && <div className="pair-pick">{[0,1].map(i=><label key={i}>Slot {i+1}
            <select aria-label={`Model slot ${i+1}`} value={choices[i] ?? ""} onChange={event=>setPair(i===0?[event.target.value,choices[1]]:[choices[0],event.target.value])}>
              {scores.map(row=><option key={row.id} disabled={row.id===choices[1-i]} value={row.id}>{row.label}</option>)}
            </select></label>)}</div>}
          <AnimatePresence mode="wait" initial={false}>
            <motion.div key={active?.id || "none"} initial={{opacity:0,x:7}} animate={{opacity:1,x:0}} exit={{opacity:0,x:-5}} transition={{duration:.18}}>
            {active && <Playback>{progress => displayed.map((row,i)=>
              <article className="lane" key={row.model}>
                <div className="section-head"><b>{data.models[row.model].label}</b><span className={row.result.verified ? "green" : "amber"}>{describe(row.result.reason)}</span></div>
                <Output kind={selected.kind} input={active.input} value={row.result.output} progress={progress} accent={i%2 ? "#b9adff" : "#d3fa85"}/>
                <footer>{millis(row.result.duration_ms)}{selected.timing==="Notebook p95" ? " · Notebook timing" : ` · ${row.result.iterations ?? "—"} iterations`}</footer>
              </article>)}</Playback>}</motion.div>
          </AnimatePresence>
        </section>
      </div>
    </LayoutGroup>}
  </>;
}

const studioExample = {
  id:"studio-maze",title:"Private routing benchmark",task:"maze",verifier:"maze-any-shortest-v1",
  budget_ms:1200,visibility:"private",source:"Maze Relay Studio starter",
  models:["kaggle-bfs","kaggle-astar"],cases:[{id:"starter-board",input:"S  ##   G",group:"starter"}]
};

function Studio({isRelay,participant,join,onSeal}) {
  const [raw,setRaw]=useState("");
  const [status,setStatus]=useState("");
  const [busy,setBusy]=useState(false);
  const {data:gate,error}=useReport(isRelay && participant ? "/api/eval/studio" : null,6000);
  function validate(download=false) {
    try {
      const draft=JSON.parse(raw);
      if(!draft.id || !draft.task || !draft.verifier || !Array.isArray(draft.models) || draft.models.length<2 ||
          !Array.isArray(draft.cases) || !draft.cases.length ||
          new Set(draft.cases.map(c=>c.id)).size!==draft.cases.length) throw Error("A draft needs compatible model keys, a verifier and unique case IDs.");
      setStatus(`${draft.cases.length} cases ready for CLI contract validation.`);
      if(download){
        const url=URL.createObjectURL(new Blob([JSON.stringify(draft,null,2)],{type:"application/json"}));
        const link=document.createElement("a");link.href=url;link.download="edition.json";link.click();
        setTimeout(()=>URL.revokeObjectURL(url),1000);
      }
      return draft;
    } catch(error) {setStatus(error.message);return null;}
  }
  async function submit() {
    const draft=validate();
    if(!draft) return;
    setBusy(true);
    try {
      const response=await fetch("/api/eval/studio",{method:"POST",headers:{"Content-Type":"application/json"},
        body:JSON.stringify(draft),signal:AbortSignal.timeout(12000)});
      const result=await response.json();
      if(!response.ok) throw Error(typeof result.detail==="string" ? result.detail : "Check the manifest fields and task contract.");
      onSeal(result.seal,draft);
    } catch(failure) {setStatus(failure.message);}
    finally {setBusy(false);}
  }
  return <><PageHead kicker="AUTHOR AN EDITION" title="Task Studio" copy="Build a benchmark manifest and send a private, sealed edition to the worker queue."/>
    {isRelay && !participant && join}
    <div className="comparison studio"><section className="card"><div className="section-head"><h2>Edition manifest</h2>
      <button onClick={() => setRaw(JSON.stringify(studioExample,null,2))}>Load example template</button></div>
      <label><span>Manifest JSON</span><textarea value={raw} onChange={event=>setRaw(event.target.value)} spellCheck="false" rows="18"/></label>
      <div className="actions">{isRelay && <button className="primary" disabled={!gate?.enabled || busy} onClick={submit}>{busy ? "Queueing…" : "Seal and queue"}</button>}
        <button onClick={()=>validate()}>Check shape</button><button onClick={()=>validate(true)}>Export draft</button></div><p role="status">{status}</p>
    </section><aside className="card"><h2>{isRelay ? "Submission policy" : "Run on your relay"}</h2>
      {isRelay && <p role="status">{error ?? (gate ? gate.enabled ? "Flagsmith admission is open." : "Flagsmith admission is closed." : participant ? "Checking Flagsmith admission…" : "Join the relay to view your policy.")}</p>}
      {gate?.limits && <p>Up to {gate.limits.max_cases} cases, {gate.limits.max_models} CPU models, and {gate.limits.max_budget_ms} ms per prediction.</p>}
      <p>Studio editions belong to your session. The evaluator checks compatible model revisions and verifies reference outputs before sealing.</p>
      <pre>python -m ops.suite run edition.json</pre></aside></div></>;
}

function useControl() {
  const [state,set] = useState({data:null,live:false});
  useEffect(()=>{
    let current=true;
    async function refresh() {
      try {
        const runtime=await read("/runtime.json");
        if(runtime.execution==="relay") {
          const data=await read("/api/eval/control");
          if(current) set({data,live:true});
          return;
        }
      } catch { /* Use the last published snapshot until the relay recovers. */ }
      try { const data=await read("/data/eval/control.json"); if(current) set({data,live:false}); }
      catch { if(current) set({data:null,live:false}); }
    }
    void refresh();
    const timer=setInterval(()=>void refresh(),12000);
    return ()=>{ current=false;clearInterval(timer); };
  },[]);
  return state;
}

function Control({consoleUrl,initialStudy,routing}) {
  const {data,live}=useControl();
  const [selected,pick]=useState(initialStudy || "ab");
  const item=data?.studies.find(row=>row.key===selected) ?? data?.studies[0];
  const last = data?.captured_at ? new Date(data.captured_at) : null;
  const stale=live && last && Date.now()-last.getTime()>120000;
  const arms=item?.report?.arms;
  const entries=Array.isArray(arms) ? arms.map(row=>[row.variant,row]) : Object.entries(arms ?? {});
  return <><PageHead kicker="NATIVE FLAGSMITH CONTROL" title="Control Room" copy="Follow the native flag, cohort, exposure, and measurement at each step of the release.">
      <span className={"status "+(live && !stale ? "green" : "amber")}>{live ? (stale?"Stale relay projection":"Live relay projection"):"Published snapshot"}</span>
      {consoleUrl && <a href={consoleUrl}>Open operator console ↗</a>}</PageHead>
    {routing}
    {!data && <div className="notice">No native projection is available yet. The operator can publish one with <code>python -m ops.control</code>.</div>}
    {data && <><div className="control-status"><div><small>Warehouse</small><b>{data.warehouse.map(entry=>entry.status).join(", ")}</b></div>
      <div><small>Native studies</small><b>{data.studies.length}</b></div><div><small>Last readback</small><b>{last?.toLocaleTimeString()}</b></div></div>
    <div className="comparison"><aside className="card case-shelf"><h2>Experiments</h2><div className="case-list">
      {data.studies.map(row=><button key={row.key} aria-pressed={row.key===item?.key} onClick={()=>pick(row.key)}>{row.title}<span>{row.status}</span></button>)}</div></aside>
      {item && <motion.section className="card compare-main" key={item.key} initial={{opacity:0,x:8}} animate={{opacity:1,x:0}}>
        <div className="section-head"><div><div className="eyebrow">Native experiment #{item.id}</div><h2>{item.title}</h2></div><span className="status">{item.status}</span></div>
        <div className="pipeline"><div><small>FLAG</small><b>{item.flag}</b></div><div><small>TASK</small><b>{item.task}</b></div><div><small>AUDIENCE WEIGHT</small><b>{item.rollout == null ? "Closed" : item.rollout+"%"}</b></div>
        <div><small>DECISION</small><b>{item.decision ?? "Pending"}</b></div></div>
        <div className="section-head"><h3>Native scorecard</h3>{item.report && <span className={item.report.counts_reconciled?"green":"amber"}>{item.report.counts_reconciled?"Ledger reconciled":"Awaiting reconciliation"}</span>}</div>
        {entries.length ? <div className="lanes">{entries.map(([key,row])=><div className="lane policy" key={key}>
          <h3>{describe(key)}</h3><b>{row.verified ?? row.conversions} / {row.exposures}</b>
          <Tube percentage={row.exposures ? (row.verified ?? row.conversions)/row.exposures : 0}/>
          <small>p95 {millis(row.p95_ms)} · {row.fallback ?? row.rescues} fallback</small></div>)}</div> : <p>Results are available after traffic has reached the native warehouse.</p>}
        <div className="control-summary"><span>Chance to win <b>{percent(item.report?.bayesian?.chance_to_win)}</b></span>
        <span>Relative lift interval <b>{percent(item.report?.bayesian?.ci_low)} – {percent(item.report?.bayesian?.ci_high)}</b></span></div>
        <p>Operator writes use a fresh reviewed digest in the Flagsmith CLI. The public dashboard displays the native readback.</p>
      </motion.section>}</div>{data.guardrails && <GuardrailDrill drill={data.guardrails}/>}{item && <ReceiptLedger key={item.key} study={item.key}/>}</>}
  </>;
}

function GuardrailDrill({drill}) {
  const [value,set]=useState(0);
  const row=drill.requests[value];
  return <section className="card control-drill">
    <div className="section-head"><div><h2>Containment replay</h2><p>{drill.source}</p></div>
      <span className="status green">{drill.same_boot ? "Same process boot" : "Multiple boots"}</span></div>
    <div className="drill-grid">
      <div className="case-list">{drill.requests.map((item,i)=><button key={item.case} aria-pressed={i===value} onClick={()=>set(i)}>
        {item.case}<span>{item.http}</span></button>)}</div>
      <AnimatePresence mode="wait" initial={false}><motion.div key={row.case} className="lane" initial={{opacity:0,x:8}} animate={{opacity:1,x:0}} exit={{opacity:0,x:-5}}>
        <div className="eyebrow">RECORDED POLICY TRACE</div><h3>{row.case}</h3>
        <div className="pipeline"><div><small>TRAIT</small><b>{row.traffic}</b></div>
          <div><small>DECISION</small><b>{describe(row.reason)}</b></div>
          <div><small>SERVED</small><b>{row.served ?? "Rejected"}</b></div><div><small>LATENCY</small><b>{millis(row.ms)}</b></div></div>
      </motion.div></AnimatePresence>
    </div>
  </section>;
}

function Monitor({liveRequests}) {
  const catalog = useReport("/data/research.json").data;
  const [live,set]=useState(null);
  useEffect(()=>{
    let current=true;
    let timer;
    read("/runtime.json").then(async value=>{
      if(value.execution!=="relay" || !current) return;
      const update=()=>read("/api/research/arrivals").then(result=>current && set(result)).catch(()=>current && set(null));
      await update();
      if(current) timer=setInterval(update,12000);
    }).catch(()=>{});
    return ()=>{current=false;clearInterval(timer);};
  },[]);
  const activeLive = live && Object.keys(live.counts).length > 0;
  const arrivals=activeLive ? live : catalog?.arrivals;
  const clock=value=>value ? new Date(value*1000).toLocaleTimeString() : "—";
  return <><PageHead kicker="SERVING OPERATIONS" title="Run Monitor" copy="Inspect paced request arrivals, effective routing and results. Each line is an observed or scheduled receipt."/>
    {liveRequests}
    <section className="card"><div className="section-head"><h2>Simulated participant traffic</h2>
      <span className="status">{activeLive ? "Relay connected":"Published snapshot"}</span></div>
      {arrivals && <div className="control-status"><div><small>Accepted</small><b>{arrivals.counts?.accepted ?? 0}</b></div>
      <div><small>Queued</small><b>{arrivals.counts?.queued ?? 0}</b></div><div><small>Next scheduled</small><b>{clock(arrivals.next_at)}</b></div></div>}
      <div className="scroll"><table><thead><tr><th>Window</th><th>Scheduled</th><th>Observed</th><th>Case</th><th>Assigned</th><th>Verdict</th><th>Latency</th></tr></thead>
      <tbody>{(arrivals?.windows ?? arrivals?.recent)?.map(row=><motion.tr layout key={row.position}><td>{row.position+1}</td><td>{clock(row.due)}</td><td>{clock(row.arrived_at)}</td><td>{row.puzzle ?? "—"}</td><td>{row.assigned ?? "—"}</td>
        <td>{describe(row.reason ?? row.state)}</td><td>{millis(row.ms)}</td></motion.tr>)}</tbody></table></div>
    </section></>;
}

function App() {
  const [route,set]=useState(params);
  const [joined,setJoined]=useState(false);
  const [recentEdition,setRecentEdition]=useState(null);
  const runtime=useReport("/runtime.json").data;
  const participant=joined || runtime?.session_present;
  const isRelay=runtime?.execution==="relay";
  const join=<JoinRelay onJoin={()=>setJoined(true)}/>;
  const local=useReport(runtime?.execution==="relay" && participant ? "/api/eval/editions" : null, 15000).data;
  const known=(local ?? []).map(item=>({id:`local-${item.seal}`,seal:item.seal,name:item.title,kind:item.task,
    detail:`Local ledger · ${item.verifier}`,tag:item.visibility==="private" ? "PRIVATE EDITION" : "SELF-HOSTED EDITION"}));
  const editions=[...datasets,...known,...(recentEdition && !known.some(item=>item.seal===recentEdition.seal) ? [recentEdition] : [])];
  function openSealed(seal,draft) {
    const id=`local-${seal}`;
    setRecentEdition({id,seal,name:draft.title,kind:draft.task,detail:`Local ledger · ${draft.verifier}`,tag:"PRIVATE EDITION"});
    go("benchmark",id);
  }
  useEffect(()=>{const change=()=>set(params());window.addEventListener("hashchange",change);return()=>window.removeEventListener("hashchange",change)},[]);
  const desired=route.get("view");
  const page=NAV.some(([key])=>key===desired)?desired:"explore";
  const replay=useReport(page==="explore" ? "/scene/maze-553.json" : null).data;
  useLayoutEffect(()=>{window.scrollTo(0,0);},[page]);
  return <MotionConfig reducedMotion="user"><a className="skip" href="#main" onClick={event=>{
    event.preventDefault();document.getElementById("main").focus();
  }}>Skip to content</a>
    <header className="topline explore-nav"><a className="brand" href="#view=explore"><img src="/mark.svg" width="28" height="28" alt=""/> Maze Relay</a>
      <nav aria-label="Workspace">{NAV.map(([key,label])=><a key={key} href={`#view=${key}`} aria-current={page===key?"page":undefined}>
        {label}{page===key && <motion.span className="navmark" layoutId="navmark"/>}</a>)}</nav><a href="#view=control" className="workspace-source">{isRelay ? "Self-hosted" : "Published evidence"}</a>
    </header><main id="main" tabIndex={-1}><AnimatePresence mode="wait" initial={false}>
      <motion.div key={page} className="route" initial={{opacity:0,y:11}} animate={{opacity:1,y:0}} exit={{opacity:0,y:-5}} transition={{duration:.22}}>
      {page==="explore" && <Explore editions={editions} replay={replay} navigate={go}>
        {isRelay && !participant && join}
      </Explore>}
      {page==="studio" && <Studio isRelay={isRelay} participant={participant} join={join} onSeal={openSealed}/>}
      {page==="research" && <Research/>}
      {page==="control" && <Control key={route.get("study")} consoleUrl={runtime?.control_console} initialStudy={route.get("study")}
        routing={<RoutingLab available={isRelay} participant={participant} consoleUrl={runtime?.control_console} dashboardUrl={runtime?.flagsmith_dashboard} join={join}/>}/>}
      {page==="monitor" && <Monitor liveRequests={isRelay && <LiveRequests participant={participant} join={join}/>}/>}
      {["arena","benchmark"].includes(page) && <Workspace kind={page} edition={route.get("edition")} id={route.get("case")} editions={editions}
        pageOffset={route.get("offset")} live={isRelay && <LiveRequests arena participant={participant} join={join}/>}/>}
      </motion.div></AnimatePresence>
    </main><footer className="site-foot"><span>Maze Relay · Evaluation and rollout</span><a href="https://github.com/LE-TAPU-KOKO/maze-relay">Source ↗</a></footer></MotionConfig>;
}

createRoot(document.getElementById("root")).render(<App/>);
