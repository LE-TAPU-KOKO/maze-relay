import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { AnimatePresence, LayoutGroup, MotionConfig, motion } from "motion/react";
import { datasets, describe, millis, percent, read, scoreRows } from "./data.js";
import { Maze, Output, Playback, Tube } from "./visuals.jsx";
import { ReceiptLedger } from "./receipt-ledger.jsx";
import "./style.css";

const NAV = [
  ["explore","Explore"],["studio","Task Studio"],["benchmark","Benchmarks"],["arena","Arena"],
  ["monitor","Run Monitor"],["control","Flagsmith Control"]
];
const params = () => new URLSearchParams(location.hash.slice(1));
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
    <div><h2>Local evaluations</h2><p>Join the relay to open its sealed editions.</p></div>
    <label>Invitation, if configured<input name="invite" type="password" maxLength="180" autoComplete="off"/></label>
    <button type="submit" disabled={busy}>{busy ? "Joining…" : "Join relay"}</button>
    {status && <p role="status">{status}</p>}
  </form>;
}

function Explore({editions}) {
  const demo=useReport("/data/lab.json").data?.replay;
  return <>
    <section className="hero">
      <div><div className="eyebrow"><span className="signal"/> MODEL EVALUATION WORKSPACE</div>
      <h1>Find the failure.<br/><em>Then ship.</em></h1>
      <p>Compare model versions on the same cases. Replay every result. Give the winning candidate a controlled rollout with Flagsmith.</p>
      <div className="actions"><button className="primary" onClick={() => go("benchmark","maze-checkpoint-matrix")}>Explore benchmarks ↗</button>
        <button onClick={() => go("control")}>Open Control Room</button></div></div>
      <motion.div className="hero-image" initial={{opacity:0,scale:.97}} animate={{opacity:1,scale:1}} transition={{duration:.65}}>
        <div className="corner"><b>CASE REPLAY</b><span>30 × 30</span></div>
        {demo && <Maze grid={demo.grid} output={demo.arena[1].path}/>}
        <div className="corner"><span>RECORDED OUTPUT</span><span className="green">VERIFIED</span></div>
      </motion.div>
    </section>
    <div className="section-head"><h2>Benchmark catalog</h2><span>Versioned tasks and model revisions</span></div>
    <div className="catalog">{editions.map((entry,index) => <motion.article className="card" key={entry.id}
      initial={{opacity:0,y:12}} animate={{opacity:1,y:0}} transition={{delay:index*.045}}>
      <div className="eyebrow">{entry.tag}</div><h3>{entry.name}</h3><p>{entry.detail}</p>
      <button className="flat" onClick={() => go("benchmark",entry.id)}>Open edition ↗</button></motion.article>)}</div>
  </>;
}

function Workspace({kind,edition,id,editions,pageOffset}) {
  const selected = editions.find(item => item.id===edition) ?? editions[0];
  const offset=selected.seal && /^\d{1,4}$/.test(pageOffset ?? "") ? Number(pageOffset) : 0;
  const reportPath=selected.seal ? `/api/eval/editions/${selected.seal}/cases?offset=${offset}` : `/data/eval/${selected.id}.json`;
  const {data,error} = useReport(reportPath, selected.seal ? 6000 : undefined);
  const [search,query] = useState("");
  const [failure,setFailure] = useState(false);
  const [modelPair, setPair] = useState([]);
  useEffect(() => {query("");setFailure(false);setPair([]);},[selected.id]);
  const active = data?.cases.find(item => item.id===id) ?? data?.cases[0];
  const caseRows = data?.receipts.filter(row => row.result?.case===active?.id) ?? [];
  const scores = data ? scoreRows(data) : [];
  const choices = modelPair.length ? modelPair : scores.slice(0,2).map(row => row.id);
  const displayed = kind === "arena" ? choices.map(key => caseRows.find(row => row.model === key)).filter(Boolean) : caseRows;
  const cases = data?.cases.filter(item => item.id.includes(search.toLowerCase()) &&
      (!failure || data.receipts.some(r=>r.result?.case===item.id && !r.result.verified))) ?? [];
  return <>
    <PageHead kicker={kind==="arena" ? "SYNCHRONIZED OUTPUT REPLAY" : "SEALED MODEL EVALUATION"} title={kind==="arena" ? "Arena" : "Benchmarks"}
      copy={kind==="arena" ? "Select a case and inspect both recorded model outputs on the same timeline." : "Every model sees the same input. Scores come from the task verifier and include measured failures."}>
      <label className="select">Edition<select aria-label="Benchmark edition" value={selected.id}
        onChange={event => go(kind,event.target.value)}>{editions.map(item=><option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
    </PageHead>
    {error && <div className="notice" role="status">{error} Published legacy cases are available in the <a href="/#evaluation">archive</a>.</div>}
    {!data && !error && <p role="status">Loading sealed edition…</p>}
    {data && <LayoutGroup>
      {kind==="benchmark" && <section className="card leaderboard">
        <div className="section-head"><div><h2>{selected.name}</h2><p>{data.total} shared inputs · {data.counts.complete ?? 0} completed model runs</p></div>
          <a href={reportPath}>Evidence JSON ↗</a></div>
        <div className="scroll"><table><thead><tr><th>Model revision</th><th>Verified</th><th>Request p95</th><th>Source</th></tr></thead>
        <tbody>{scores.map(row=><motion.tr layout key={row.id}><td><b>{row.label}</b><small>{row.revision}</small></td>
          <td><div className="score"><b>{row.verified} / {row.total}</b><Tube percentage={row.total ? row.verified/row.total : 0}/></div></td>
          <td>{millis(row.p95)}</td><td>{row.source.startsWith("https://")?<a href={row.source}>Artifact ↗</a>:"Reference"}</td></motion.tr>)}</tbody></table></div>
        {selected.kind==="maze" && !selected.seal && <p>Request latency includes worker effects. The original matrix used NumPy on CPU for the written models and CUDA for HRM and EBR. The recursive baseline edition used CUDA for both models.</p>}
        <div className="seal"><code>{data.seal}</code> Immutable edition fingerprint</div>
      </section>}
      <div className="comparison">
        <aside className="card case-shelf"><div className="section-head"><h2>Cases</h2><small>{cases.length}</small></div>
          <label><span>Find case</span><input placeholder="Case ID" value={search} onChange={event=>query(event.target.value)}/></label>
          <label className="check"><input type="checkbox" checked={failure} onChange={event=>setFailure(event.target.checked)}/> Show failures</label>
          {selected.seal && <label className="select">Case page<select aria-label="Case page" value={offset}
            onChange={e=>go(kind,selected.id,null,Number(e.target.value))}>
              {Array.from({length:Math.ceil(data.total/20)},(_,index)=><option key={index} value={index*20}>Page {index+1}</option>)}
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
                <footer>{millis(row.result.duration_ms)} · {row.result.iterations ?? "—"} iterations</footer>
              </article>)}</Playback>}</motion.div>
          </AnimatePresence>
        </section>
      </div>
    </LayoutGroup>}
  </>;
}

function Studio() {
  const examples = useReport("/data/eval/banking-intent.json").data;
  const [raw,setRaw]=useState("");
  const [status,setStatus]=useState("");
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
    } catch(error) {setStatus(error.message);}
  }
  return <><PageHead kicker="AUTHOR AN EDITION" title="Task Studio" copy="Draft a benchmark contract and check its shape before sealing it in the local relay."/>
    <div className="comparison studio"><section className="card"><div className="section-head"><h2>Edition manifest</h2>
      <button disabled={!examples} onClick={() => setRaw(JSON.stringify({...examples.edition,visibility:"private",cases:examples.cases.slice(0,1).map(item=>({...item,expected:0}))},null,2))}>Load example template</button></div>
      <label><span>Manifest JSON</span><textarea value={raw} onChange={event=>setRaw(event.target.value)} spellCheck="false" rows="18"/></label>
      <div className="actions"><button className="primary" onClick={()=>validate()}>Check shape</button><button onClick={()=>validate(true)}>Export draft</button></div><p role="status">{status}</p>
    </section><aside className="card"><h2>Seal on your relay</h2><p>Replace the template’s reference label and keep holdout cases private. Run the sealed manifest using the registered verifier.</p><pre>python -m ops.suite run edition.json</pre>
      <p>Browser checks cover the manifest shape. The evaluator enforces task schemas, model compatibility and valid expected outputs before sealing.</p></aside></div></>;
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

function Control() {
  const {data,live}=useControl();
  const [selected,pick]=useState(null);
  const item=data?.studies.find(row=>row.key===selected) ?? data?.studies[0];
  const last = data?.captured_at ? new Date(data.captured_at) : null;
  const stale=live && last && Date.now()-last.getTime()>120000;
  const arms=item?.report?.arms;
  const entries=Array.isArray(arms) ? arms.map(row=>[row.variant,row]) : Object.entries(arms ?? {});
  return <><PageHead kicker="NATIVE FLAGSMITH CONTROL" title="Control Room" copy="Follow the native flag, cohort, exposure, and measurement at each step of the release.">
      <span className={"status "+(live && !stale ? "green" : "amber")}>{live ? (stale?"Stale relay projection":"Live relay projection"):"Published snapshot"}</span></PageHead>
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
      </motion.section>}</div>{data.guardrails && <GuardrailDrill drill={data.guardrails}/>}{item?.key==="ab" && <ReceiptLedger/>}</>}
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

function Monitor() {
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
    <section className="card"><div className="section-head"><h2>Simulated participant traffic</h2>
      <span className="status">{activeLive ? "Relay connected":"Published snapshot"}</span></div>
      {arrivals && <div className="control-status"><div><small>Accepted</small><b>{arrivals.counts?.accepted ?? 0}</b></div>
      <div><small>Queued</small><b>{arrivals.counts?.queued ?? 0}</b></div><div><small>Next scheduled</small><b>{clock(arrivals.next_at)}</b></div></div>}
      <div className="scroll"><table><thead><tr><th>Window</th><th>Scheduled</th><th>Observed</th><th>Case</th><th>Assigned</th><th>Verdict</th><th>Latency</th></tr></thead>
      <tbody>{arrivals?.recent?.map(row=><motion.tr layout key={row.position}><td>{row.position+1}</td><td>{clock(row.due)}</td><td>{clock(row.arrived_at)}</td><td>{row.puzzle ?? "—"}</td><td>{row.assigned ?? "—"}</td>
        <td>{describe(row.reason ?? row.state)}</td><td>{millis(row.ms)}</td></motion.tr>)}</tbody></table></div>
      <p><a href="/#monitor">Open the legacy live request inspector ↗</a></p>
    </section></>;
}

function App() {
  const [route,set]=useState(params);
  const [joined,setJoined]=useState(false);
  const runtime=useReport("/runtime.json").data;
  const participant=joined || runtime?.session_present;
  const local=useReport(runtime?.execution==="relay" && participant ? "/api/eval/editions" : null, 15000).data;
  const editions=[...datasets,...(local ?? []).map(item=>({id:`local-${item.seal}`,seal:item.seal,name:item.title,kind:item.task,
    detail:`Local ledger · ${item.verifier}`,tag:"SELF-HOSTED EDITION"}))];
  useEffect(()=>{const change=()=>set(params());window.addEventListener("hashchange",change);return()=>window.removeEventListener("hashchange",change)},[]);
  const desired=route.get("view");
  const page=NAV.some(([key])=>key===desired)?desired:"explore";
  return <MotionConfig reducedMotion="user"><a className="skip" href="#main">Skip to content</a>
    <header className="topline"><a className="brand" href="#view=explore"><img src="/mark.svg" width="28" height="28" alt=""/> Maze Relay</a>
      <nav aria-label="Workspace">{NAV.map(([key,label])=><a key={key} href={`#view=${key}`} aria-current={page===key?"page":undefined}>
        {label}{page===key && <motion.span className="navmark" layoutId="navmark"/>}</a>)}</nav><a href="/#overview" className="archive">Archive ↗</a>
    </header><main id="main"><AnimatePresence mode="wait" initial={false}>
      <motion.div key={page} className="route" initial={{opacity:0,y:11}} animate={{opacity:1,y:0}} exit={{opacity:0,y:-5}} transition={{duration:.22}}>
      {page==="explore" && <>{runtime?.execution==="relay" && !participant && <JoinRelay onJoin={()=>setJoined(true)}/>}<Explore editions={editions}/></>}
      {page==="studio" && <Studio/>}{page==="control" && <Control/>}{page==="monitor" && <Monitor/>}
      {["arena","benchmark"].includes(page) && <Workspace kind={page} edition={route.get("edition")} id={route.get("case")} editions={editions} pageOffset={route.get("offset")}/>}
      </motion.div></AnimatePresence>
    </main><footer className="site-foot"><span>Maze Relay · Evaluation and rollout</span><a href="https://github.com/LE-TAPU-KOKO/maze-relay">Source ↗</a></footer></MotionConfig>;
}

createRoot(document.getElementById("root")).render(<App/>);
