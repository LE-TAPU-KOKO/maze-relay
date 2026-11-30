import React, { useEffect, useRef, useState } from "react";
import { motion, useReducedMotion } from "motion/react";

export function Maze({ grid, output, progress = 1, accent = "#d3fa85" }) {
  const ref = useRef(null);
  useEffect(() => {
    const canvas = ref.current;
    const ctx = canvas.getContext("2d");
    const n = Math.sqrt(grid.length);
    if (!Number.isInteger(n)) return;
    const step = canvas.width / n;
    ctx.fillStyle = "#121f1c";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    for (let i=0;i<grid.length;i++) {
      ctx.fillStyle=grid[i]==="#" ? "#31443e" : "#1a2f28";
      ctx.fillRect(i%n*step+.5,Math.floor(i/n)*step+.5,step-1,step-1);
    }
    const center = i => [(i%n+.5)*step,(Math.floor(i/n)+.5)*step];
    ctx.lineJoin="round";
    ctx.lineCap="round";
    ctx.strokeStyle=accent;
    ctx.lineWidth=Math.max(2,step*.22);
    ctx.beginPath();
    (output ?? []).slice(0,Math.ceil((output?.length || 0)*progress)).forEach((i,j) => j ? ctx.lineTo(...center(i)):ctx.moveTo(...center(i)));
    ctx.stroke();
    for (const [token,color] of [["S","#a3daf3"],["G","#ffbf94"]]) {
      const index=grid.indexOf(token);
      if (index < 0) continue;
      ctx.beginPath();ctx.fillStyle=color;ctx.arc(...center(index),step*.35,0,Math.PI*2);ctx.fill();
    }
  }, [grid,output,progress,accent]);
  return <canvas className="maze" ref={ref} width="570" height="570" aria-label="Maze board and verified route"/>;
}

function Hanoi({ disks, output, progress }) {
  const towers = [Array.from({length: disks},(_,i) => disks-i),[],[]];
  const moves = Math.ceil((output?.length ?? 0)*progress);
  for (const [disk,from,to] of (output ?? []).slice(0,moves)) {
    towers[from].pop();
    towers[to].push(disk);
  }
  return <div className="hanoi" aria-label={`Tower of Hanoi after ${moves} moves`}>
    {towers.map((tower,i) => <div className="peg" key={i}>{tower.map(disk =>
      <svg className="disk" key={disk} viewBox="0 0 126 15" role="img" aria-label={`Disk ${disk}`}>
        <rect x={63-(disk/disks*55+5)} y="2" width={disk/disks*110+10} rx="3" height="11"/>
      </svg>
    )}</div>)}</div>;
}

export function Output({kind, input, value, progress=1, accent}) {
  if(kind==="maze") return <Maze grid={input} output={value} progress={progress} accent={accent}/>;
  if(kind==="hanoi") return <Hanoi disks={input} output={value} progress={progress}/>;
  if(kind==="clrs-lcs") {
    if(!Array.isArray(value) || !value.length) return <p>No valid trace was returned.</p>;
    const revealed=Math.round(value.length*progress);
    return <div className="trace-result">
      <div className="trace-grid" style={{gridTemplateColumns:`repeat(${value.length},minmax(0,1fr))`}}
        role="img" aria-label={`Final trace matrix, ${revealed} of ${value.length} rows visible`}>
        {value.flatMap((row,y)=>row.map((cell,x)=><span key={y*value.length+x} data-cell={y<revealed ? cell : undefined}>
          {y<revealed && (cell===-1 ? "·" : cell)}</span>))}
      </div>
      <details><summary>Open trace prompt</summary><pre>{input}</pre></details>
    </div>;
  }
  if(kind==="sudoku") {
    const open=[...input].filter(digit=>digit==="0").length;
    let remaining=Math.round(open*progress);
    return <div className="sudoku" role="img" aria-label="Sudoku clues and model solution">{[...input].map((clue,i)=>{
      const digit=clue==="0" ? (remaining-- > 0 ? value?.[i] : null) : clue;
      return <span key={i} className={clue!=="0" ? "given" : ""}>{digit && digit!=="0" ? digit : "·"}</span>;
    })}</div>;
  }
  if(kind!=="intent") return <pre>{JSON.stringify({input,output:value},null,2)}</pre>;
  return <div className="intent-output"><span>MODEL ROUTE</span><b>{value?.label !== undefined ? `Intent #${value.label}` : "Manual review"}</b><small>{input}</small></div>;
}

export function Playback({ children, duration = 3.8 }) {
  const reduced = useReducedMotion();
  const [progress,set] = useState(1);
  const [playing,play] = useState(false);
  useEffect(() => {
    if (!playing) return;
    let frame,start;
    const update = time => {
      start ??= time;
      const value=Math.min((time-start)/(duration*1000),1);
      set(value);
      if(value<1) frame=requestAnimationFrame(update);
      else play(false);
    };
    frame=requestAnimationFrame(update);
    return () => cancelAnimationFrame(frame);
  },[playing,duration]);
  return <><div className="lanes">{children(progress)}</div>
    <div className="scrub"><button onClick={() => reduced ? set(1) : play(!playing)}>{playing ? "Pause" : "Play recorded outputs"}</button>
      <input aria-label="Replay position" type="range" min="0" max="100" value={Math.round(progress*100)}
        onChange={event => {play(false);set(Number(event.target.value)/100)}} />
      <small>{Math.round(progress*100)}%</small></div></>;
}

export function Tube({ percentage }) {
  return <svg className="tube" viewBox="0 0 220 6" aria-hidden="true">
    <rect x="0" y="0" width="220" height="6" rx="3" fill="#d7e1d8"/>
    <motion.rect x="0" y="0" initial={{width:0}} animate={{width:Math.max(0,Math.min(percentage,1))*220}}
      height="6" rx="3" fill="#639344" />
  </svg>;
}
