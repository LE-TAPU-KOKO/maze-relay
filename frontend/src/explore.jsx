import React, { useEffect, useRef, useState } from "react";
import { useReducedMotion } from "motion/react";
import { Maze } from "./visuals.jsx";
import "./explore.css";

const WORKFLOW = [
  { title:"Seal the comparison", copy:"Give each revision the same inputs and a fixed deadline. The task verifier keeps the answer and records which outputs actually passed.", view:"studio", action:"Open Task Studio" },
  { title:"Replay the failure", copy:"Inspect the exact request and compare both outputs at the same replay position. Browse Maze-Hard, intent routing, Sudoku, or Hanoi.", view:"arena", action:"Open Arena" },
  { title:"Release by cohort", copy:"Flagsmith decides who enters an experiment, assigns the model, and applies cohort overrides. Check the independent receipt next to the native Bayesian scorecard.", view:"control", action:"Open Control Room" }
];

export function Explore({ editions, replay, navigate, children }) {
  const page = useRef(null);
  const mast = useRef(null);
  const canvas = useRef(null);
  const scrub = useRef(null);
  const catalog = useRef(null);
  const reduced = useReducedMotion();
  const [ready,setReady] = useState(false);
  const modelTrace = replay?.arena?.find(item=>item.model==="wsp") ?? replay?.arena?.[0];

  useEffect(() => {
    if (reduced === true) return;
    let disposed = false;
    let media;
    Promise.all([import("gsap"),import("gsap/ScrollTrigger")]).then(([{gsap},{ScrollTrigger}])=>{
      if (disposed) return;
      gsap.registerPlugin(ScrollTrigger);
      media = gsap.matchMedia();
      media.add("(prefers-reduced-motion: no-preference)", () => {
        gsap.from(page.current.querySelectorAll("[data-intro]"), {
          opacity:0,y:18,duration:.7,stagger:.095,ease:"power3.out",clearProps:"transform,opacity"
        });
        page.current.querySelectorAll("[data-reveal]").forEach(element=>{
          gsap.from(element,{opacity:.15,y:23,duration:.58,ease:"power2.out",clearProps:"transform,opacity",
            scrollTrigger:{trigger:element,start:"top 93%",once:true}});
        });
        ScrollTrigger.create({trigger:mast.current,start:"top top",end:"bottom top",scrub:true,
          onUpdate:self=>scrub.current?.(self.progress)});
      });
    }).catch(()=>{});
    return ()=>{disposed=true;media?.revert();};
  },[reduced]);

  useEffect(()=>{
    if (!modelTrace?.path || reduced === true) return;
    let disposed = false;
    let terrain;
    const host=canvas.current;
    import("./terrain-scene.js").then(({makeTerrain})=>{
      if (disposed || !host) return;
      terrain = makeTerrain(host,replay.grid,modelTrace.path,()=>{
        scrub.current=null;
        setReady(false);
      });
      if (!terrain) return;
      scrub.current = terrain.paint;
      terrain.paint(Math.max(0,Math.min(1,-mast.current.getBoundingClientRect().top/mast.current.offsetHeight)));
      setReady(true);
    }).catch(()=>{});
    return ()=>{disposed=true;scrub.current=null;terrain?.dispose();};
  },[replay,modelTrace,reduced]);

  function showCatalog() {
    catalog.current.scrollIntoView({behavior:reduced ? "auto" : "smooth", block:"start"});
    catalog.current.focus({preventScroll:true});
  }

  return <div className="explore" ref={page}>
    <section className="launch-hero hero" ref={mast} aria-labelledby="launch-head">
      <div className="launch-copy">
        <p className="launch-kicker" data-intro>Model evaluation and rollout</p>
        <h1 id="launch-head"><span data-intro>Know what</span><span data-intro>ships.</span></h1>
        <p className="launch-summary" data-intro>Find where a model fails, replay the evidence, and use Flagsmith to decide where it can serve.</p>
        <div className="launch-actions" data-intro>
          <button className="launch-primary" onClick={showCatalog}>Explore benchmarks <span aria-hidden="true">↓</span></button>
          <button onClick={()=>navigate("control")}>Open Control Room <span aria-hidden="true">↗</span></button>
        </div>
      </div>
      <figure className="launch-figure" aria-label="Recorded LoopedWSP path on Maze-Hard">
        <div className="launch-instrument"><span>Maze-Hard / Recorded input</span><span>30 × 30</span></div>
        <div className="launch-terrain">
          {replay && <div className={ready && reduced !== true ? "terrain-fallback is-hidden" : "terrain-fallback"}>
            <Maze grid={replay.grid} output={modelTrace?.path}/>
          </div>}
          <div className="terrain-renderer" ref={canvas}/>
        </div>
        <figcaption><i/>Verified LoopedWSP output <span>{ready && reduced !== true ? "Scroll to trace" : "Case replay"}</span></figcaption>
      </figure>
    </section>
    <div className="launch-proof" aria-label="Evidence from the original release">
      <div data-reveal><strong>800</strong><span>reconciled release requests</span></div>
      <div data-reveal><strong>+18.47<span> pp</span></strong><span>verified within budget</span></div>
      <div data-reveal><strong>431 <small>→</small> 144</strong><span>CLI evidence tokens</span></div>
    </div>
    <section className="launch-workflow" aria-labelledby="launch-workflow">
      <header data-reveal><p className="launch-kicker">Release workflow</p>
        <h2 id="launch-workflow">Start with a case.<br/>End with a decision.</h2></header>
      <div className="launch-steps">{WORKFLOW.map(step=><article key={step.view} data-reveal>
        <h3>{step.title}</h3><p>{step.copy}</p>
        <button onClick={()=>navigate(step.view)}>{step.action} <span aria-hidden="true">↗</span></button>
      </article>)}</div>
    </section>
    <section className="launch-catalog" ref={catalog} tabIndex={-1} aria-labelledby="launch-catalog">
      <div className="launch-catalog-title" data-reveal><h2 id="launch-catalog">Benchmark catalog</h2><p>Versioned inputs and model revisions</p></div>
      {children}
      <div className="launch-editions">{editions.map(entry=><article key={entry.id} data-reveal>
        <p className="launch-kicker">{entry.tag}</p><h3>{entry.name}</h3><p>{entry.detail}</p>
        <button onClick={()=>navigate("benchmark",entry.id)} aria-label={"Open " + entry.name}>Open edition <span aria-hidden="true">↗</span></button>
      </article>)}</div>
    </section>
  </div>;
}
