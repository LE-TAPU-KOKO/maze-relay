"""Turn measured evidence and narration timings into editable HyperFrames scenes."""
import argparse
from collections import defaultdict
from html import escape
from pathlib import Path
from math import ceil
import csv
import json
import shutil
import subprocess
import textwrap

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
EVIDENCE = ROOT/"evidence"
ASSETS = HERE/"assets"
CUTS = ASSETS/"cuts"

def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

def copy_media():
    folders = {"fonts": ROOT/"web/fonts", "media": EVIDENCE/"media"}
    for name, source in folders.items():
        shutil.copytree(source, ASSETS/name, dirs_exist_ok=True)
    shutil.copy2(ROOT/"web/mark.svg", ASSETS/"mark.svg")
    (ASSETS/"vendor").mkdir(parents=True, exist_ok=True)
    for path in ["gsap/dist/gsap.min.js","three/build/three.module.js","three/build/three.core.js"]:
        shutil.copy2(HERE/"node_modules"/path, ASSETS/"vendor"/Path(path).name)

def crop_video(title, source, start, duration, crop_filter=None):
    file = CUTS/(title+".mp4")
    CUTS.mkdir(parents=True, exist_ok=True)
    if file.exists():
        return
    filters = [crop_filter] if crop_filter else []
    filters += ["scale=1280:-2", "fps=30", f"tpad=stop_mode=clone:stop_duration={duration:.3f}"]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(start), "-i", str(source), "-t", str(duration),
                    "-vf", ",".join(filters), "-an", "-c:v", "libx264", "-preset", "fast",
                    "-crf", "18", "-pix_fmt", "yuv420p", str(file)], check=True)

def header(label, state):
    return f'<header class="film-top"><span><img src="assets/mark.svg" alt="">Maze Relay</span><b class="tag">{label}</b></header><footer class="film-bottom">{state}</footer>'

def head(title, note=""):
    return f'<div class="headline reveal"><h2>{title}</h2>{f"<p>{note}</p>" if note else ""}</div>'

def notes(values):
    return '<aside class="notes">'+''.join(f'<div class="note reveal"><small>{a}</small><b>{b}</b><p>{c}</p></div>' for a,b,c in values)+'</aside>'

def image(src, cls):
    return f'<div class="{cls} viewport"><img src="assets/media/{src}.png" alt=""></div>'

def video(name, duration, cls="deckshot", start=0, media_start=0, source=None):
    src=source or f"cuts/{name}.mp4"
    return f'<div class="{cls} viewport"><video id="{name}-video" class="clip" data-start="{start:.3f}" data-duration="{duration:.3f}" data-media-start="{media_start:.3f}" data-track-index="1" data-has-audio="false" data-hf-media-start-basis="local" src="assets/{src}" muted playsinline></video></div>'

def cue(id, start, end, track, source, volume):
    return f'<audio class="clip" id="{id}" data-start="{start:.3f}" data-duration="{end-start:.3f}" data-track-index="{track}" data-volume="{volume}" src="assets/audio/{source}"></audio>'

def stamp(seconds):
    t=round(seconds*1000)
    m,t=divmod(t,60000);s,ms=divmod(t,1000)
    return f"00:{m:02}:{s:02}.{ms:03}"

def chart(model, arm, hue):
    rate=100*arm["conversions"]/arm["exposures"]
    return (f'<div class="chart-row reveal"><div><div class="model">{model}</div><div class="serial">'
            f'{arm["conversions"]} / {arm["exposures"]} verified</div></div><div><div class="track">'
            f'<div class="fill" style="--value:{rate:.3f}%;--bar:{hue}"><span class="number">{rate:.2f}%</span></div></div>'
            f'<div class="measure">p95 {arm["p95_ms"]/1000:.2f} s &nbsp; / &nbsp; {arm["rescues"]} rescues</div></div></div>')

def trace(label, arm):
    path="M0 135 L94 135 106 128 117 143 133 119 143 160 162 75 178 132 201 135 330 135 349 128 366 146 389 101 400 151 420 135 550 135 571 132 593 140 608 109 627 149 644 135 760 135"
    return (f'<div class="trace reveal"><div class="serial">{label} · identical LoopedWSP</div>'
            f'<strong>{arm["conversions"]}/{arm["exposures"]}</strong><div class="serial">verified solves</div>'
            f'<svg viewBox="0 15 760 165" aria-hidden="true"><line x1="0" y1="135" x2="760" y2="135"/><path class="draw" pathLength="1" d="{path}" stroke="#cefb89"/></svg></div>')

def timeline_for_shot(id, length, cue_starts):
    move = {
        "hook": '''
            tl.from(".cover .phrase h1",{y:45,opacity:0,duration:.64},.05)
              .to(".benchmark",{y:-35,opacity:0,duration:.38}, C[1]-.12)
              .from(".wrong",{y:62,opacity:0,duration:.56},C[1]-.08)
              .to(".wrong",{y:-38,opacity:0,duration:.38},C[2]-.18)
              .from(".hero-title",{y:53,opacity:0,duration:.68},C[2]-.08)
              .from(".sweep",{scaleX:0,duration:1.7},C[2]+.1);
        ''',
        "run": '''
            tl.from(".run .deckshot",{x:-80,scale:.96,opacity:0,duration:.55},.08)
              .from(".run .note",{y:23,opacity:0,duration:.48,stagger:2.3}, C[1]-.45)
              .to(".run .deckshot video",{scale:1.10,x:-32,y:13,duration:.75},C[2]+.55);
        ''',
        "arena": '''tl.from(".arena .deckshot",{y:74,scale:.94,opacity:0,duration:.6},.05).from(".arena .ribbon",{scale:.88,opacity:0,duration:.45},2.3);''',
        "aa": '''tl.from(".trace",{y:40,opacity:0,duration:.60,stagger:.13},.78).from(".draw",{strokeDasharray:"0 1",duration:2.05,stagger:.15},1.5).from(".pass",{y:22,opacity:0,duration:.5},3.95);''',
        "ab": '''tl.from(".stream-math",{y:48,opacity:0,duration:.7},.32)
              .from(".stream-pixel",{scaleY:0,duration:.3,stagger:{each:.018,from:"start"}},.55)
              .to(".stream-math",{opacity:0,y:-52,duration:.47},C[1]-.88)
              .from(".chart-head",{opacity:0,duration:.45},C[1]-.5)
              .from(".chart-row",{x:-55,opacity:0,duration:.65,stagger:.3},C[1]-.8).from(".fill",{scaleX:0,duration:1.28,stagger:.38,ease:"expo.out"},C[1]-.45).from(".chart-notes",{y:34,opacity:0,duration:.5},C[2]-.32);''',
        "native": '''tl.from(".native .sheet",{x:-54,opacity:0,duration:.63},.05).from(".annotate",{x:46,opacity:0,duration:.48},1.3).from(".bracket",{scaleX:0,duration:.62},2.2).to(".native .sheet img",{scale:1.12,y:-24,duration:1.4},4.0);''',
        "release": '''tl.from(".release .deckshot",{y:50,opacity:0,duration:.64},.08).from(".receipt-bar>*",{x:-35,opacity:0,stagger:.52,duration:.43},C[1]-1.2).to(".release .deckshot video",{scale:1.045,duration:2.0},C[1]);''',
        "sla": '''tl.from(".sla .deckshot",{x:-63,opacity:0,duration:.61},.1).from(".sla .note",{y:25,opacity:0,duration:.43,stagger:2.8},1.25).from(".rule",{x:35,opacity:0,duration:.52},4.1).to(".sla .deckshot video",{scale:1.1,x:-52,y:11,duration:.62},4.2);''',
        "safety": '''tl.from(".node",{scale:.96,opacity:0,duration:.43,stagger:.83},.5).from(".routepath",{strokeDasharray:"0 1",duration:1.28,stagger:.25},1.1).from(".emergency",{y:22,opacity:0,duration:.5},5.15);''',
        "agent": '''tl.from(".term-line",{x:-16,opacity:0,duration:.4,stagger:.6},.65).from(".token .fill",{scaleX:0,duration:1.05,stagger:.6},2.3).from(".phase-line",{x:50,opacity:0,duration:.45},4.8);''',
        "close": '''tl.from(".outro .brand>*",{y:36,opacity:0,duration:.68,stagger:.14},.12);'''
    }[id]
    return f"""const C={json.dumps(cue_starts)}; const tl=gsap.timeline({{paused:true,defaults:{{ease:"power3.out"}}}});
       tl.from(".headline",{{y:43,opacity:0,duration:.62}},.03);
       {move}
       tl.to({{}},{{duration:.001}}, {length-.001:.3f});
       (window.__timelines ||= {{}})["{id}"]=tl;"""

def main():
    copy_media()
    voice=read(HERE/"timeline.json")
    when=.46
    by=defaultdict(list)
    for index,v in enumerate(voice):
        gap=.20 if by[v["chapter"]] else .26
        when+=gap
        start=round(when,3);when+=v["speechDuration"]
        by[v["chapter"]].append((start,round(when,3),v))
        when+=.12
        ix=index+1
        if ix==len(voice) or voice[ix]["chapter"]!=v["chapter"]:when+=.56
    starts={id:entries[0][0]-.38 for id,entries in by.items()}
    starts["hook"]=0
    names=list(by)
    total=round(when+2.25,3)
    lengths={id:round((starts[names[n+1]] if n+1<len(names) else total)-starts[id],3) for n,id in enumerate(names)}
    crop_video("runcontrol", ASSETS/"media/control.webm", .1, 8.25, "crop=1380:820:30:38")
    crop_video("runwsp", ASSETS/"media/weight_written.webm", 2.0, lengths["run"]-8.25, "crop=1380:820:30:38")
    crop_video("arena-live", ASSETS/"media/arena.webm", .85, lengths["arena"], "crop=1440:710:0:45")
    crop_video("promote-live", ASSETS/"media/promotion.webm", 3.25, 5.75, "crop=1200:480:240:80")
    crop_video("strict-live", ASSETS/"media/sla-routing.webm", .25, lengths["sla"]-3.1, "crop=1250:690:165:105")
    aa=read(EVIDENCE/"aa-summary.json")
    ab=read(EVIDENCE/"ab-summary.json")
    sla=read(EVIDENCE/"sla-routing.json")["readbacks"]
    agent=read(EVIDENCE/"cli-token-footprint.json")
    boot=escape(read(EVIDENCE/"after-promotion.json")["boot"])
    aa=sorted(aa["arms"],key=lambda a:a["variant"]!="control")
    abarms=sorted(ab["arms"],key=lambda a:a["variant"]!="control")
    pages={}
    pages["hook"]=(video("cinema",7.99,"viewport",source="maze-cinema.mp4")+'<div class="shade"></div>'+
      '<div class="phrase benchmark"><h1>Win the<br>benchmark.</h1></div><div class="phrase wrong"><h1>Miss the<br><span class="lime">request.</span></h1></div>'+
      '<div class="phrase hero-title"><h1>Maze Relay</h1><p>Release control for live model inference.</p></div><div class="sweep"></div>')
    pages["run"]=head("One request. One assigned model.","Gradient-trained Sapient HRM  /  LoopedWSP with agent-written weights")+(
        '<div class="deckshot viewport"><video class="clip" id="runcontrol-video" data-start="0" data-duration="8.25" data-track-index="1" src="assets/cuts/runcontrol.mp4" muted></video>'
        f'<video class="clip" id="runwsp-video" data-start="8.25" data-hf-media-start-basis="local" data-duration="{lengths["run"]-8.25:.3f}" data-track-index="1" src="assets/cuts/runwsp.mp4" muted></video></div>')+notes([
        ("01 · identity","Read the traits","Flagsmith SDK resolves the participant."),
        ("02 · assignment","Resolve variant","The keyed variation selects the worker."),
        ("03 · conversion","Verify the path","Shortest, valid and within the deadline.")])
    pages["arena"]=head("The head-to-head.","Same board. Isolated model workers.")+video("arena-live",lengths["arena"])+'<div class="ribbon">ARENA  ·  0 EXPOSURES</div>'
    pages["aa"]=head("Calibrate the instrument.","Native A/A · 200 unique training mazes")+'<div class="twin">'+trace("Control",aa[0])+trace("Replica",aa[1])+'</div><div class="pass"><i></i>50% native win probability<span>Ledger reconciled · 0 exclusions</span></div>'
    pages["ab"]=head("Then send 800 held-out mazes.","Verified model solve within 20 seconds · 1 request per simulated identity")+'<div class="compare"><div class="chart-head"><span>0%</span><span>25%</span><span>50%</span><span>75%</span><span>100%</span></div>'+chart("Sapient HRM · control",abarms[0],"#8abaff")+chart("LoopedWSP · candidate",abarms[1],"#d3fe8d")+f'<div class="chart-notes"><strong>+{ab["absolute_gain_pp"]:.2f} pp</strong><span>Absolute gain · all 800 receipts reconciled</span></div></div>'
    pixels="".join('<i class="stream-pixel"></i>' for _ in range(160))
    pages["ab"]+=f'<div class="stream-math"><div class="serial">Sealed schedule</div><strong>800</strong><span>distinct identities <b>×</b> 1 held-out maze</span><div class="pixel-grid">{pixels}</div></div>'
    ci=ab["ci"]
    pages["native"]=head("Flagsmith makes the case.")+image("bayesian-analysis","sheet")+'<div class="bracket"></div>'+f'<div class="annotate"><div class="serial">Relative lift</div><strong>+{ab["native_lift"]*100:.1f}%</strong><p>95% credible interval<br>+{ci[0]*100:.1f}% to +{ci[1]*100:.1f}%</p><p>&gt;99.99% win probability</p></div>'
    pages["release"]=head("Promote on the next request.")+(
        '<div class="deckshot viewport"><img src="assets/media/completed-dashboard.png" alt="">'
        '<video class="clip" id="promotion-take" data-start="0" data-duration="5.75" data-track-index="1" '
        'src="assets/cuts/promote-live.mp4" muted></video></div>')+f'<div class="receipt-bar"><div><small>BEFORE</small><b>Sapient HRM</b></div><span>→</span><div><small>AFTER</small><b>LoopedWSP</b></div><span class="result">Same boot · {boot}</span></div>'
    pages["sla"]=head("Keep the fast lane.")+image("sla-feature-dashboard","deckshot")+video("strict-live",lengths["sla"]-3.1,start=3.1)+f'<aside class="notes"><div class="note"><span class="serial">20 s · Standard</span><b>LoopedWSP</b><p>{int(sla[0]["ms"]):,} ms in this observed request</p></div><div class="rule">sla_ms &lt; 1500</div><div class="note"><span class="serial">1.25 s · Strict</span><b class="blue">Sapient HRM</b><p>{int(sla[1]["ms"]):,} ms in this observed request</p></div></aside>'
    pages["safety"]=head("Contain the cohort.","Readback from a separate local safety drill")+'''
     <div class="diagram"><svg viewBox="0 0 1648 405" aria-hidden="true"><path class="routepath" pathLength="1" stroke="#b4ec8d" d="M316 204 H600 M925 204 H1070 Q1110 204 1110 161 V125 Q1110 86 1150 86 H1340"/><path class="routepath" pathLength="1" stroke="#f6ba80" d="M925 204 H1070 Q1110 204 1110 243 V304 Q1110 337 1150 337 H1340"/></svg>
     <div class="node source"><small>LIVE INPUT</small><strong>Participant</strong></div><div class="node policy"><small>FLAGSMITH SEGMENT</small><strong>Shift guardrail</strong></div><div class="node target"><small>CLEAN SENTINEL</small><strong>Model served</strong></div><div class="node target alt"><small>SHIFTED TRAFFIC</small><strong>Verified rescue</strong></div></div>
     <div class="emergency"><strong>GLOBAL STOP</strong><span>Bypass model dispatch · preserve verified fallback</span></div>'''
    pages["agent"]=head("Give the operator a smaller surface.","Flagsmith CLI v2 · REST readback · reusable Agent Skill")+f'''
      <div class="terminal-grid"><div class="terminal"><div class="termcap"><span>operator · local environment</span><span>CLI v2</span></div><div class="code">
      <div class="term-line"><em>$</em> python -m ops.agent inspect</div><div class="term-line">feature &nbsp; solver_route</div><div class="term-line">warehouse &nbsp; connected</div><div class="term-line">next &nbsp; request_promotion_approval</div></div></div>
      <div><div class="serial token-label">Identical result facts</div><div class="token"><div class="track"><div class="fill" style="--value:100%;--bar:#8abaff"></div></div><span>{agent['unfiltered']['tokens']}</span></div>
      <div class="token"><div class="track"><div class="fill" style="--value:33.4%;--bar:#d3fe8d"></div></div><span>{agent['projected']['tokens']}</span></div><div class="token-note">Tool-response tokens for one native result read<br>Full output → projected output</div></div></div>
      <div class="phase-line"><span>Inspect</span><span>→</span><span>Review digest</span><span>→</span><span>Approve</span><span>→</span><span>Verify live</span></div>'''
    pages["close"]=video("cinema-close",lengths["close"],"viewport",media_start=8,source="maze-cinema.mp4")+'<div class="shade"></div><div class="brand"><img src="assets/mark.svg" alt=""><h1>Maze Relay</h1><div class="tagline">Ship the model that earns the traffic.</div><div class="command">docker compose up -d --build</div><div class="repo">github.com/LE-TAPU-KOKO/maze-relay</div></div>'
    labels={
      "hook":("Model release","Powered by self-hosted Flagsmith"),
      "run":("Inference runtime","Recorded live during the active A/B"),
      "arena":("Separate benchmark","Recorded 1v1 replay"),
      "aa":("Integrity check","Native A/A · verified against the ledger"),
      "ab":("Release experiment","HRM on RTX 4050 · LoopedWSP on CPU"),
      "native":("Bayesian analysis","Recorded native Flagsmith scorecard"),
      "release":("Approved rollout","Native completion · same participant and maze"),
      "sla":("Latency segment","Flagsmith override persists after promotion"),
      "safety":("Guardrails","Observed policy readback · zero experiment enrollment"),
      "agent":("Open source operations","Projection retains the same counts and inference"),
      "close":("Open source","Flagsmith · Toggle Wars")}
    (HERE/"compositions").mkdir(exist_ok=True)
    links=[]
    captions=["WEBVTT",""]
    audio=[]
    for id, entries in by.items():
        length=lengths[id]
        start=starts[id]
        cls={"hook":"cover","close":"outro"}.get(id,id)
        if id=="hook":
            # Hold the camera's last opening frame under the product reveal.
            pages[id]=pages[id].replace('data-duration="7.990"','data-duration="'+f'{length:.3f}'+'"')
        html=(f'<html lang="en" data-composition-id="{id}"><body><template>'
              f'<div id="{id}-root" class="scene {cls}" data-composition-id="{id}" data-duration="{length:.3f}" data-width="1920" data-height="1080">'
              +header(*labels[id])+pages[id]+f'<script>{timeline_for_shot(id,length,[round(s-start,3) for s,_,v in entries])}</script></div></template></body></html>')
        (HERE/"compositions"/f"{id}.html").write_text(html,encoding="utf8")
        links.append(f'<div id="{id}-host" class="clip" data-composition-id="{id}" data-composition-src="compositions/{id}.html" data-start="{start:.3f}" data-duration="{length:.3f}" data-track-kind="graphics" data-track-index="0" data-width="1920" data-height="1080"></div>')
        for s,e,v in entries:
            audio.append(cue(v["media"][:-4],s,e,3,v["media"],1))
            words=v["caption"].split()
            count=max(1,ceil(len(v["caption"])/87))
            parts=[" ".join(words[len(words)*k//count:len(words)*(k+1)//count]) for k in range(count)]
            groups=[textwrap.wrap(part,width=48,break_long_words=False,break_on_hyphens=False) for part in parts]
            n=sum(len(" ".join(g)) for g in groups)
            offset=s
            for g in groups:
                end=offset+(e-s)*len(" ".join(g))/n
                captions.extend([f"{stamp(offset)} --> {stamp(end)}","\n".join(g),""])
                offset=end
    music="score.wav"
    score_cmd=["python",str(HERE/"score.py"),str(total),json.dumps(list(starts.values())),
               json.dumps([entry[:2] for vals in by.values() for entry in vals])]
    subprocess.run(score_cmd,cwd=HERE,check=True)
    audio.append(cue("music",0,total,4,music,.75))
    doc=f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Maze Relay | Launch film</title>
    <link rel="stylesheet" href="launch.css"><script src="assets/vendor/gsap.min.js"></script></head><body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{total:.3f}" data-width="1920" data-height="1080">
    {"".join(links)}{"".join(audio)}<script>window.__timelines ||= {{}};window.__timelines.main = gsap.timeline({{paused:true}});</script></div></body></html>'''
    (HERE/"index.html").write_text(doc,encoding="utf8")
    (HERE/"captions.vtt").write_text("\n".join(captions),encoding="utf8")
    print("Master",round(total,1),"seconds",[(k,round(v,1)) for k,v in starts.items()])

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--prepare", type=Path, metavar="MAZE_TRAIN_CSV",
                        help="Copy render inputs and prepare the Three.js scene from training row 1")
    args=parser.parse_args()
    if args.prepare:
        import sys
        sys.path.insert(0,str(ROOT))
        from harness.tasks import shortest
        copy_media()
        with args.prepare.open(newline="",encoding="utf8") as source:
            rows=csv.DictReader(source)
            next(rows)
            grid=next(rows)["question"]
        (ASSETS/"maze.json").write_text(json.dumps({"grid":grid,"path":shortest(grid)}),encoding="utf8")
    else:
        main()
