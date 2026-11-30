import React, { Component, lazy, Suspense, useCallback, useEffect, useRef, useState } from "react";
import { useReducedMotion } from "motion/react";
import "lenis/dist/lenis.css";
import "./explore.css";

const MazeScene = lazy(()=>import("./terrain-scene.jsx"));
const WORKFLOW = [
  { title:"Seal the comparison", copy:"Give each revision the same inputs and a fixed deadline. The task verifier records which outputs passed.", view:"studio", action:"Open Task Studio" },
  { title:"Replay the failure", copy:"Inspect the exact case and compare model outputs at the same replay position.", view:"arena", action:"Open Arena" },
  { title:"Release by cohort", copy:"Flagsmith controls eligibility, assignment, and safety overrides. Compare the independent receipt with the native Bayesian scorecard.", view:"control", action:"Open Control Room" }
];

class RenderFallback extends Component {
  state = {failed:false};
  static getDerivedStateFromError() {return {failed:true};}
  componentDidCatch() {this.props.onError();}
  render() {return this.state.failed ? null : this.props.children;}
}

export function Explore({ editions, replay, navigate, children }) {
  const track=useRef(null), sticky=useRef(null), catalog=useRef(null);
  const scroll=useRef(null), progress=useRef(0), tilt=useRef({x:0,y:0}), requestFrame=useRef(null);
  const reduced=useReducedMotion();
  const [ready,setReady]=useState(false), [failed,setFailed]=useState(false), [stage,setStage]=useState(0);
  const canRender=!!replay?.verified && reduced!==true && !failed;
  const onReady=useCallback(()=>setReady(true),[]);
  const onLost=useCallback(()=>{setReady(false);setFailed(true);},[]);

  useEffect(()=>{
    if (reduced===true || failed) return;
    let disposed=false;
    let stop;
    Promise.all([import("gsap"),import("gsap/ScrollTrigger"),import("lenis")]).then(([{gsap},{ScrollTrigger},{default:Lenis}])=>{
      const section=track.current, hero=sticky.current;
      if(disposed || !section || !hero) return;
      gsap.registerPlugin(ScrollTrigger);
      const lenis=new Lenis({autoRaf:false,smoothWheel:true,syncTouch:false,stopInertiaOnNavigate:true});
      const update=()=>ScrollTrigger.update();
      const tick=time=>lenis.raf(time*1000);
      lenis.on("scroll",update);
      gsap.ticker.add(tick);
      scroll.current=lenis;
      const state={value:0};
      const animation=gsap.to(state,{
        value:1,ease:"none",
        scrollTrigger:{trigger:section,start:()=>"top "+getComputedStyle(hero).top,
          end:()=>"+="+Math.max(1,section.offsetHeight-hero.offsetHeight),scrub:.25},
        onUpdate:()=>{
          if(disposed || !hero.isConnected) return;
          progress.current=state.value;
          requestFrame.current?.();
          setStage(state.value<.30 ? 0 : state.value<.80 ? 1 : 2);
          const exit=Math.max(0,(state.value-.8)/.2);
          hero.style.setProperty("--hero-exit",String(exit));
        }
      });
      stop=()=>{
        animation.scrollTrigger?.kill();
        animation.kill();
        lenis.off("scroll",update);
        lenis.destroy();
        gsap.ticker.remove(tick);
        scroll.current=null;
      };
    }).catch(()=>setFailed(true));
    return ()=>{disposed=true;stop?.();};
  },[reduced,failed]);

  function showCatalog() {
    catalog.current.focus({preventScroll:true});
    if(scroll.current) scroll.current.scrollTo(catalog.current,{offset:-70});
    else catalog.current.scrollIntoView({behavior:"auto",block:"start"});
  }

  function pointAt(event) {
    if(event.pointerType!=="mouse") return;
    const box=event.currentTarget.getBoundingClientRect();
    tilt.current.x=Math.max(-1,Math.min(1,2*(event.clientX-box.left)/box.width-1));
    tilt.current.y=Math.max(-1,Math.min(1,2*(event.clientY-box.top)/box.height-1));
    requestFrame.current?.();
  }

  return <div className="explore">
    <section className={"launch-track"+(failed ? " launch-track-static" : "")} ref={track} aria-labelledby="launch-head">
      <div className="launch-hero hero" ref={sticky}>
        <div className="launch-copy">
          <p className="launch-kicker"><i/>Model evaluation &amp; rollout</p>
          <h1 id="launch-head"><span>Know</span>{" "}<span>what</span>{" "}<span>ships.</span></h1>
          <p className="launch-summary">Compare model checkpoints on shared benchmarks, trace failures in 3D, and promote winners safely with Flagsmith.</p>
          <div className="launch-actions">
            <button className="launch-primary" onClick={showCatalog}>Explore benchmarks <span aria-hidden="true">↓</span></button>
            <button onClick={()=>navigate("control")}>Open Control Room <span aria-hidden="true">↗</span></button>
          </div>
        </div>
        <figure className="launch-figure" aria-label="Maze-Hard with a recorded verified route and an illustrative dead end">
          <div className="launch-terrain" onPointerMove={pointAt} onPointerLeave={()=>{tilt.current={x:0,y:0};requestFrame.current?.();}}>
            <div className={ready && canRender ? "terrain-fallback is-hidden" : "terrain-fallback"} aria-hidden="true">
              <img src="/scene/maze-553-poster.webp" alt="" width="1201" height="1014" fetchPriority="high" decoding="async"/>
            </div>
            {canRender && <div className="terrain-renderer" aria-hidden="true">
              <RenderFallback onError={onLost}><Suspense fallback={null}>
                <MazeScene grid={replay.grid} path={replay.verified} branch={replay.illustrative} progress={progress} tilt={tilt} requestFrame={requestFrame} onReady={onReady} onLost={onLost}/>
              </Suspense></RenderFallback>
            </div>}
          </div>
          <figcaption>
            <span className="terrain-chip terrain-dataset">Maze-Hard · 30×30</span>
            <a className="terrain-chip terrain-verified" href="#view=benchmark&edition=maze-full-holdout&case=maze-553"><i/>Verified · LoopedWSP</a>
          </figcaption>
        </figure>
        <div className="launch-scroll">
          <span>{!canRender ? "Recorded verified route" : ["Scroll to trace · 01","Verified route · 02","Benchmark catalog · 03"][stage]}</span>
          {canRender && <span aria-hidden="true">↓</span>}
        </div>
        <div className="launch-legend"><i/>Illustrative dead end</div>
      </div>
    </section>
    <section className="launch-catalog" ref={catalog} tabIndex={-1} aria-labelledby="launch-catalog">
      <div className="launch-catalog-title"><h2 id="launch-catalog">Benchmark catalog</h2><p>Versioned inputs and model revisions</p></div>
      {children}
      <div className="launch-editions">{editions.map(entry=><article key={entry.id}>
        <p className="launch-kicker">{entry.tag}</p><h3>{entry.name}</h3><p>{entry.detail}</p>
        <button onClick={()=>navigate("benchmark",entry.id)} aria-label={"Open " + entry.name}>Open edition <span aria-hidden="true">↗</span></button>
      </article>)}</div>
    </section>
    <div className="launch-proof" aria-label="Evidence from the original release">
      <div><strong>800</strong><span>reconciled release requests</span></div>
      <div><strong>+18.47<span> pp</span></strong><span>verified within budget</span></div>
      <div><strong>431 <small>→</small> 144</strong><span>CLI evidence tokens</span></div>
    </div>
    <section className="launch-workflow" aria-labelledby="launch-workflow">
      <header><p className="launch-kicker">Release workflow</p><h2 id="launch-workflow">Start with a case.<br/>End with a decision.</h2></header>
      <div className="launch-steps">{WORKFLOW.map(step=><article key={step.view}>
        <h3>{step.title}</h3><p>{step.copy}</p>
        <button onClick={()=>navigate(step.view)}>{step.action} <span aria-hidden="true">↗</span></button>
      </article>)}</div>
    </section>
  </div>;
}
