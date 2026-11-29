"use strict";
const {total, starts: start, cues, observed} = JSON.parse(document.getElementById("film-data").textContent);
const tl = gsap.timeline({paused:true, defaults:{ease:"power2.inOut"}});
const $ = selector => document.querySelector(selector);
const board = "#board-main";
const alternate = "#board-secondary";
const runTime = start.run;
const arenaTime = start.arena;
const assignTime = cues.run[1] + .65;
const verifierTime = cues.run[2] + .40;
const secondRun = cues.run[2] + 2.70;
const scoreTime = cues.ab[1] - .28;

function reveal(selector, at, from={x:48}, duration=.63) {
  tl.set(selector,{visibility:"visible"},at);
  tl.fromTo(selector,{...from,opacity:0},{...Object.fromEntries(Object.keys(from).map(key=>[key,key==="scale"?1:0])),
              opacity:1,duration,ease:"power3.out"},at);
}
function conceal(selector, at, to={x:-40}, duration=.45) {
  tl.to(selector,{...to,opacity:0,duration,ease:"power2.in"},at);
  tl.set(selector,{visibility:"hidden"},at+duration);
}
function replaceText(selector, value, at) {
  const target = $(selector);
  tl.to(target,{opacity:0,duration:.13,ease:"power1.in"},at);
  tl.set(target,{textContent:value},at+.13);
  tl.to(target,{opacity:1,duration:.24,ease:"power1.out"},at+.14);
}
function cleanHeading(from,to,at) {
  if (from) tl.to(from,{opacity:0,duration:.18,ease:"power2.in"},at-.14);
  if (to) tl.fromTo(to,{opacity:0},{opacity:1,duration:.27,ease:"power2.out",immediateRender:false},at+.10);
}
function exchange(from,to,at,entrance={x:52},exit={x:-38}) {
  conceal(from,at-.14,exit,.49);
  reveal(to,at+.10,entrance,.66);
}
function followPath(path, cursor, at, duration, stop=1) {
  const length = path.getTotalLength();
  const position = {progress:0};
  tl.to(cursor,{opacity:1,duration:.17},at);
  tl.fromTo(position,{progress:0},{progress:stop,duration,ease:"none",
    onUpdate(){
      const p=path.getPointAtLength(length*position.progress);
      cursor.setAttribute("cx",p.x);
      cursor.setAttribute("cy",p.y);
    }},at);
  tl.to(cursor,{opacity:0,duration:.30},at+duration);
}
function trace(route, parent, at, duration) {
  const path = $(route);
  tl.set(path,{strokeDashoffset:1.002,opacity:1},at);
  tl.to(path,{strokeDashoffset:0,duration,ease:"none"},at);
  followPath(path,$(parent+" .cursor"),at,duration);
}

gsap.set(".plane,.decision-shell,.decision-state",{visibility:"hidden",opacity:0});
gsap.set("#intro-benchmark",{visibility:"visible",opacity:1});
tl.fromTo("#intro-benchmark .hero-copy",{opacity:.76,x:32},{opacity:1,x:0,duration:.54,ease:"power3.out"},0);
tl.set(".meter-dot",{x:0},0);
tl.fromTo(".meter-fill",{scaleX:0},{scaleX:1,duration:total,ease:"none"},0);
tl.to(".meter-dot",{x:971,duration:total,ease:"none"},0);

exchange("#intro-benchmark","#intro-request",cues.hook[1]-.08,{x:58},{x:-63});
exchange("#intro-request","#intro-brand",cues.hook[2]-.10,{y:44},{y:-42});
tl.fromTo("#intro-brand .kicker",{opacity:0,x:-25},{opacity:1,x:0,duration:.64},cues.hook[2]+.23);

conceal("#intro-brand",runTime-.17,{x:-72},.55);
tl.to("#intro-film",{opacity:0,duration:1.31,ease:"sine.inOut"},runTime-.85);
tl.to("#camera-shade",{opacity:0,duration:1.15,ease:"sine.inOut"},runTime-.85);
reveal("#run",runTime+.13,{x:70},.74);
tl.set("#arena-copy, #board-secondary, .chain-row",{opacity:0},runTime);
tl.fromTo(board,{scale:.93},{scale:1,duration:1.13,ease:"expo.out"},runTime+.1);
tl.to("#chain-identity",{opacity:1,x:0,duration:.47},runTime+1.12);
tl.to("#chain-route",{opacity:1,x:0,duration:.49},assignTime-.21);
trace("#trace-hrm",board,assignTime+.45,3.1);
replaceText(board+" .route-meta","Verified · "+observed.capture[0].ms.toLocaleString("en-US")+" ms",assignTime+3.55);
tl.to("#chain-verifier",{opacity:1,x:0,duration:.48},verifierTime);
tl.to("#trace-hrm",{opacity:0,duration:.43},secondRun-.28);
replaceText("#variant-label","weight_written → wsp",secondRun-.32);
replaceText(board+" .board-title","LoopedWSP",secondRun-.30);
replaceText(board+" .route-meta","Trace selected by Flagsmith",secondRun-.18);
trace("#trace-wsp",board,secondRun,2.15);
replaceText(board+" .route-meta","Verified · "+observed.capture[1].ms.toLocaleString("en-US")+" ms",secondRun+1.93);

conceal("#run-copy",arenaTime-.12,{x:-53},.48);
reveal("#arena-copy",arenaTime+.10,{x:50},.64);
tl.to("#arena-copy .chain-row",{opacity:1,x:0,duration:.47,stagger:.32},arenaTime+2.63);
tl.to(board,{x:-91,y:137,scale:.63,duration:1.10,ease:"power3.inOut"},arenaTime-.38);
tl.fromTo(alternate,{x:114,y:28,opacity:0},{x:0,y:0,opacity:1,duration:.90,ease:"power3.out"},arenaTime+.14);
replaceText(board+" .board-title","Sapient HRM",arenaTime+.55);
replaceText(board+" .route-meta","Racing the same maze",arenaTime+.46);
replaceText(alternate+" .route-meta","Racing the same maze",arenaTime+.54);
tl.to("#trace-wsp",{opacity:0,duration:.43},arenaTime+.43);
trace("#trace-arena-hrm",board,arenaTime+1.02,1.37);
trace("#trace-arena-wsp",alternate,arenaTime+1.02,2.45);
for (const [id, record, pace] of [[board,observed.arena.arena[0],2.23],[alternate,observed.arena.arena[1],3.33]]) {
  replaceText(id+" .route-meta",record.model_ms.toLocaleString("en-US")+" ms · verified",arenaTime+pace);
  replaceText(id+" .route-chip",observed.arenaSteps+" steps",arenaTime+pace+.11);
}

exchange("#run","#setup",start.setup,{y:45},{x:-77});
tl.fromTo("#setup .flag-config>div",{opacity:0,y:22},{opacity:1,y:0,duration:.65,stagger:.39},start.setup+1.1);
replaceText("#flag-draft-weight","100%",start.setup+4.25);
replaceText("#setup .flag-state","• Running",start.setup+4.25);
exchange("#setup","#aa",start.aa,{y:45},{x:-77});
tl.fromTo("#aa .stat",{opacity:0,y:45},{opacity:1,y:0,duration:.75,stagger:.26,ease:"power3.out"},start.aa+.47);
tl.to("#aa .signalline",{strokeDashoffset:0,duration:1.85,stagger:.16,ease:"none"},start.aa+1.05);
tl.fromTo("#aa .integrity",{opacity:0,x:-29},{opacity:1,x:0,duration:.61},start.aa+3.21);

exchange("#aa","#cohort",start.ab,{x:84},{x:-48});
gsap.utils.toArray("#cohort .tile").forEach((tile,index)=>{
  const at=start.ab+.55+index/799*4.65;
  tl.fromTo(tile,{opacity:.06},{opacity:1,duration:.24,ease:"sine.out"},at);
});
exchange("#cohort","#ab",scoreTime,{y:49},{y:-48});
tl.fromTo("#ab .score-fill",{scaleX:0},{scaleX:1,duration:1.48,stagger:2.31,ease:"expo.out"},scoreTime+.45);
tl.fromTo("#ab .score-micro",{opacity:.15,x:-18},{opacity:1,x:0,duration:.49,stagger:1.2},cues.ab[2]-.63);
tl.fromTo("#ab .abs-gain",{opacity:0,y:25},{opacity:1,y:0,duration:.72},cues.ab[2]+.23);

exchange("#ab","#decision-shell",start.native,{y:37},{x:-55});
reveal("#native",start.native+.25,{x:37},.65);
reveal("#native-decision",start.native+.48,{x:44},.70);
tl.fromTo("#native-decision .fs-interval",{scaleX:0},{scaleX:1,duration:1.1,ease:"power3.out"},start.native+1.24);
tl.fromTo("#native-decision .fs-estimate",{opacity:0,y:5},{opacity:1,y:0,duration:.55},start.native+2.05);
tl.fromTo("#native-decision tbody tr",{opacity:.22,y:8},{opacity:1,y:0,duration:.50,stagger:.32},start.native+2.18);
exchange("#native","#release",start.release,{x:47},{x:-55});
exchange("#native-decision","#release-decision",start.release+.07,{x:48},{x:-49});
tl.fromTo("#release-decision .flag-receipts>div",{opacity:.06,y:18},{opacity:1,y:0,duration:.53,stagger:1.15},start.release+1.1);
tl.fromTo("#release-decision .flag-boot",{opacity:0,x:-23},{opacity:1,x:0,duration:.64},cues.release[1]-.40);
exchange("#release","#sla",start.sla,{x:49},{x:-41});
exchange("#release-decision","#sla-decision",start.sla+.10,{x:52},{x:-57});
tl.fromTo("#sla-decision .flag-drawer",{x:840},{x:0,duration:.94,ease:"power3.out"},start.sla+1.1);
tl.fromTo("#sla-decision .flag-scrim",{opacity:0},{opacity:1,duration:.8},start.sla+1.14);
tl.fromTo("#sla-decision .flag-sla-reads",{opacity:0,y:29},{opacity:1,y:0,duration:.63},cues.sla[1]-.35);
exchange("#decision-shell","#safety",start.safety,{x:49},{x:-42});
tl.to("#safety .network",{strokeDashoffset:0,duration:1.74,stagger:.80,ease:"none"},start.safety+.77);
const safetyLinks=[...document.querySelectorAll("#safety .network")];
followPath(safetyLinks[0],$(".sentinel-packet"),start.safety+2.4,1.62,.79);
followPath(safetyLinks[1],$(".rescue-packet"),start.safety+3.08,1.73,.78);
tl.fromTo("#safety .release-block",{x:38,opacity:.12},{x:0,opacity:1,duration:.60,stagger:.55,ease:"power3.out"},start.safety+.48);
tl.fromTo("#safety .stopstrip",{opacity:0,y:20},{opacity:1,y:0,duration:.64},start.safety+4.75);

exchange("#safety","#agent",start.agent,{y:48},{y:-43});
tl.fromTo("#agent .term-line",{opacity:0,x:-19},{opacity:1,x:0,duration:.52,stagger:1.44},start.agent+.82);
tl.fromTo("#agent .tool-steps>div",{opacity:0,x:23},{opacity:1,x:0,duration:.46,stagger:1.25},cues.agent[1]-.22);
exchange("#agent","#tokens",start.tokens,{x:55},{x:-48});
tl.fromTo("#tokens .term-line",{opacity:0,x:-19},{opacity:1,x:0,duration:.5,stagger:1.02},start.tokens+.65);
tl.fromTo("#tokens .token-track i",{scaleX:0},{scaleX:1,duration:1.2,stagger:2.7},start.tokens+1.8);
tl.fromTo("#tokens .saving",{opacity:0,y:26},{opacity:1,y:0,duration:.61},start.tokens+6.15);
exchange("#tokens","#reuse",start.reuse,{y:48},{y:-43});
tl.fromTo("#reuse .term-line,#reuse .tool-steps>div",{opacity:0,y:16},{opacity:1,y:0,duration:.46,stagger:.51},start.reuse+.57);
conceal("#reuse",start.close-.12,{x:-58},.52);
tl.fromTo("#exit-film",{opacity:0},{opacity:1,duration:1.28,ease:"sine.inOut"},start.close-.56);
tl.to("#camera-shade",{opacity:1,duration:1.28,ease:"sine.inOut"},start.close-.56);
reveal("#close",start.close+.13,{x:37},.84);
tl.fromTo("#close .command",{opacity:0,y:22},{opacity:1,y:0,duration:.57},start.close+1.27);

for (const [at, section, footer] of [
  [runTime,"INFERENCE ROUTING","RECONSTRUCTED FROM RECORDED REQUESTS"],
  [arenaTime,"HEAD-TO-HEAD","REPLAY OF A RECORDED ARENA MATCH"],
  [start.setup,"EXPERIMENT SETUP","REBUILT FLAGSMITH 2.295.2 DASHBOARD"],
  [start.aa,"A/A CALIBRATION","NATIVE CALIBRATION RESULTS"],
  [start.ab,"A/B EXPERIMENT","ONE REQUEST PER SIMULATED IDENTITY"],
  [start.native,"BAYESIAN SCORECARD","VISUALIZATION OF NATIVE FLAGSMITH RESULTS"],
  [start.release,"LIVE PROMOTION","RECONSTRUCTED FROM OPERATOR AND SERVING RECEIPTS"],
  [start.sla,"SEGMENT POLICY","OBSERVED POST-PROMOTION REQUESTS"],
  [start.safety,"GUARDRAILS","SEPARATE LOCAL SAFETY REHEARSAL"],
  [start.agent,"OPERATOR WORKFLOW","CLI V2 · HUMAN APPROVAL · SERVING READBACK"],
  [start.tokens,"TRACK 04 · TOKEN EFFICIENCY","ONE NATIVE SCORECARD READ · REPRODUCIBLE MEASUREMENT"],
  [start.reuse,"TRACK 03 · OPEN SOURCE","MODEL · VERIFIER · FALLBACK · FLAGSMITH KEY"],
  [start.close,"OPEN SOURCE","FLAGSMITH · TOGGLE WARS"],
]) {
  replaceText("#section-name",section,at-.12);
  replaceText("#foot-note",footer,at-.12);
}
// Keep one legible headline at each seam while the panels and paths overlap.
for (const [from,to,at] of [
  ["#intro-benchmark .copy","#intro-request .copy",cues.hook[1]-.08],
  ["#intro-request .copy","#intro-brand .copy",cues.hook[2]-.10],
  ["#intro-brand .copy","#run-copy .copy",runTime+.04],
  ["#run-copy .copy","#arena-copy .copy",arenaTime],
  ["#arena-copy .copy","#setup .wide",start.setup],
  ["#setup .wide","#aa .wide",start.aa],
  ["#aa .wide","#cohort .wide",start.ab],
  ["#cohort .wide","#ab .wide",scoreTime],
  ["#ab .wide","#native .wide",start.native+.12],
  ["#native .wide","#release .wide",start.release],
  ["#release .wide","#sla .wide",start.sla],
  ["#sla .wide","#safety .wide",start.safety],
  ["#safety .wide","#agent .wide",start.agent],
  ["#agent .wide","#tokens .wide",start.tokens],
  ["#tokens .wide","#reuse .wide",start.reuse],
  ["#reuse .wide","#close .copy",start.close+.04],
]) cleanHeading(from,to,at);
for (const at of [runTime, start.ab, start.native, start.close]) {
  tl.fromTo(".sweep",{x:-1250,opacity:0},{x:0,opacity:.40,duration:.37,ease:"power2.in"},at-.30);
  tl.to(".sweep",{x:1250,opacity:0,duration:.54,ease:"power3.out"},at+.07);
}
tl.to({},{duration:.001}, total-.001);
window.__timelines = {main:tl};
