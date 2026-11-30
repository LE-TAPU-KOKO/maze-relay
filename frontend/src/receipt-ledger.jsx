import React, { useEffect, useState } from "react";
import { motion } from "motion/react";
import { describe, millis, read } from "./data.js";
import { Maze, Playback } from "./visuals.jsx";

const models = {hrm:"Sapient HRM",wsp:"LoopedWSP",rescue:"Independent fallback"};

export function ReceiptLedger({study}) {
  const [archive,setArchive] = useState(null);
  const [page,setPage] = useState(0);
  const [rows,setRows] = useState([]);
  const [selected,setSelected] = useState("");
  const [error,setError] = useState("");
  useEffect(() => {
    let current = true;
    read("/data/cases/index.json").then(data => { if (current) setArchive(data.studies[study]); })
      .catch(failure => { if (current) setError(failure.message); });
    return () => { current = false; };
  },[study]);
  const filename = archive?.pages[page];
  useEffect(() => {
    if (!filename) return;
    let current = true;
    setRows([]);
    setError("");
    read("/data/cases/" + filename).then(data => {
      if (current) {
        setRows(data);
        setSelected(data[0]?.puzzle ?? "");
      }
    }).catch(failure => { if (current) setError(failure.message); });
    return () => { current = false; };
  },[filename]);
  const item = rows.find(row => row.puzzle === selected);
  if (!archive && !error) return null;
  return <section className="card receipt-ledger" aria-busy={!!filename && !rows.length && !error}>
    <div className="section-head"><div><h2>Recorded study requests</h2>
      <p>Compare the actual assignment and serving result across {archive?.count ?? "the published"} simulated requests.</p></div>
      <span className="status">{describe(study)}</span></div>
    {error && <p className="notice" role="status">{error}</p>}
    {archive && <div className="drill-grid">
      <div>
        <label className="select">Receipt page<select value={page} onChange={event => setPage(Number(event.target.value))}>
          {archive.pages.map((file,index) => <option key={file} value={index}>Page {index+1} of {archive.pages.length}</option>)}
        </select></label>
        <div className="case-list">{rows.map(row => <button key={row.puzzle} aria-pressed={row.puzzle===selected} onClick={() => setSelected(row.puzzle)}>
          Dataset row {row.row}<span>{row.converted ? "Verified" : describe(row.reason)}</span>
        </button>)}</div>
      </div>
      {item && <motion.article key={item.puzzle} className="lane" initial={{opacity:0}} animate={{opacity:1}}>
        <div className="section-head"><h3>Dataset row {item.row}</h3><span className={item.converted ? "green" : "amber"}>{describe(item.reason)}</span></div>
        <div className="pipeline"><div><small>VARIANT</small><b>{describe(item.variant)}</b></div>
          <div><small>ASSIGNED</small><b>{models[item.assigned] ?? item.assigned}</b></div>
          <div><small>SERVED</small><b>{models[item.served] ?? item.served}</b></div>
          <div><small>LATENCY</small><b>{millis(item.ms)}</b></div></div>
        <Playback>{progress => <Maze grid={item.grid} output={item.path} progress={progress}/>}</Playback>
        <footer>{item.served === "rescue" ? "Displayed path came from fallback." : "Displayed path came from the serving model."} · {item.iterations ?? "—"} model iterations</footer>
      </motion.article>}
    </div>}
  </section>;
}
