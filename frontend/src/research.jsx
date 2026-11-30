import React, { useEffect, useRef, useState } from "react";
import { describe, millis, read } from "./data.js";
import { Maze, Playback } from "./visuals.jsx";

const evidence="https://github.com/LE-TAPU-KOKO/maze-relay/blob/main/evidence/";

export function Research() {
  const [data,setData]=useState(null);
  const [boards,setBoards]=useState([]);
  const [query,setQuery]=useState("");
  const [status,setStatus]=useState("");
  const [chosen,pick]=useState("");
  const probe=useRef(null);
  useEffect(()=>{
    let mounted=true;
    Promise.all([read("/data/research.json"),read("/data/paper-boards.json")])
      .then(([report,rows])=>{if(mounted){setData(report);setBoards(rows);}})
      .catch(error=>{if(mounted)setStatus(error.message);});
    return ()=>{mounted=false;};
  },[]);
  const selected=boards.find(board=>board.puzzle===chosen);
  useEffect(()=>{if(selected) probe.current?.focus();},[selected]);
  const claims=data?.claims.filter(row=>[row.title,row.claim,row.label].some(text=>text.toLowerCase().includes(query.trim().toLowerCase()))) ?? [];
  return <>
    <header className="page-head"><div><div className="eyebrow">Paper evidence</div><h1>Research</h1>
      <p>Trace measurements back to the LoopedWSP paper. Open a case to inspect what the model returned within the run’s budget.</p></div>
      {data && <a href={data.paper}>Read the paper ↗</a>}</header>
    <section className="card research-feature"><div className="section-head"><div><h2>Measured comparisons</h2>
      <p>Canonical matches and independently verified outputs on sealed cases.</p></div></div>
      <div className="actions">
        <a href="#view=benchmark&edition=maze-full-holdout">Full 1,000-case holdout ↗</a>
        <a href="#view=benchmark&edition=maze-fixed-compute">FPRM iteration caps ↗</a>
        <a href="#view=benchmark&edition=maze-ebr-breadth">EBR restart selection ↗</a>
        <a href="#view=benchmark&edition=maze-weight-efficiency">Five compact checkpoints ↗</a>
        <a href="#view=benchmark&edition=clrs-text-lcs">CLRS-Text recurrence ↗</a>
        <a href="#view=benchmark&edition=reference-v1">Robustness comparison ↗</a>
        <a href="#view=benchmark&edition=budget-v1">Iteration budget ↗</a>
        <a href="#view=benchmark&edition=kaggle-maze-baselines">Kaggle Notebook faceoff ↗</a>
      </div>
    </section>
    {status && <p className="notice" role="status">{status}</p>}
    {data && <section className="card research-register">
      <div className="section-head"><h2>Claim and evidence register</h2>
        <label>Filter research claims<input value={query} onChange={event=>setQuery(event.target.value)} type="search"/></label></div>
      <div className="claim-grid">{claims.map(row=><article className="lane" key={row.title}>
        <span className="eyebrow">{row.label}</span><h3>{row.title}</h3><p>{row.claim}</p><p>{row.scope}</p>
        {!!row.observations.length && <div className="actions">{row.observations.map((item,index)=>
          item.size ? <button key={item.puzzle} aria-pressed={chosen===item.puzzle} onClick={()=>pick(item.puzzle)}>
            {item.size}×{item.size} · {describe(item.verdict)}</button>
          : <small key={index}>{item.disks ? item.disks+" disks" : describe(item.verdict)}{item.moves ? " · "+item.moves+" moves" : ""}</small>)}</div>}
        {!!row.evidence.length && <div className="actions">{row.evidence.map(file=><a key={file} href={evidence+encodeURIComponent(file)}>{file.replace(/\.json$/,"")} ↗</a>)}</div>}
      </article>)}</div>
      {!claims.length && <p>No claims match this filter.</p>}
    </section>}
    {selected && <section className="card research-feature" ref={probe} tabIndex={-1} aria-label="Recorded paper probe">
      <div className="section-head"><h2>{selected.size}×{selected.size} maze</h2><button onClick={()=>pick("")}>Close replay</button></div>
      <p>{describe(selected.verdict)} · {millis(selected.ms)} · {selected.iterations ?? "—"} iterations</p>
      <Playback key={selected.puzzle}>{progress=><Maze grid={selected.grid} output={selected.path} progress={progress}/>}</Playback>
    </section>}
  </>;
}
