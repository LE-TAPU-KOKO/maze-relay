"""Assemble an evidence-driven motion film from redacted receipts and native results."""
import argparse
import csv
from html import escape
import itertools
import json
from math import ceil
from pathlib import Path
import shutil
import subprocess
import sys
import textwrap

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
EVIDENCE = ROOT / "evidence"
ASSETS = HERE / "assets"

from film import dashboard

def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

def prepare(train):
    from harness.tasks import grid_id, shortest
    (ASSETS / "vendor").mkdir(parents=True, exist_ok=True)
    shutil.copytree(ROOT / "web/fonts", ASSETS / "fonts", dirs_exist_ok=True)
    shutil.copy2(ROOT / "web/mark.svg", ASSETS / "mark.svg")
    subprocess.run(["ffmpeg","-v","error","-y","-i",str(EVIDENCE/"media/running-dashboard.png"),
                    "-vf","crop=26:26:7:13","-frames:v","1",str(ASSETS/"flagsmith-mark.png")],check=True)
    for src in ("gsap/dist/gsap.min.js", "three/build/three.module.js", "three/build/three.core.js"):
        shutil.copy2(HERE / "node_modules" / src, ASSETS / "vendor" / Path(src).name)
    fixture = read(HERE / "request-paths.json")
    with train.open(newline="", encoding="utf8") as source:
        grid = next(row["question"] for row in csv.DictReader(source)
                    if grid_id(row["question"]) == fixture["puzzle_hash"])
    (ASSETS / "maze.json").write_text(json.dumps({"grid": grid, "path": shortest(grid)}), encoding="utf8")

def make_audio(voice):
    when = .46
    starts = {}
    cues = {}
    clips = []
    lines = ["WEBVTT", ""]
    speech_times = []
    for chapter, group in itertools.groupby(voice, lambda entry: entry["chapter"]):
        when += .26
        starts[chapter] = round(when-.38, 3)
        cues[chapter] = []
        for entry in group:
            start = round(when, 3)
            end = round(when + entry["speechDuration"], 3)
            cues[chapter].append(start)
            speech_times.append([start, end])
            clips.append(audio(entry["media"][:-4], entry["media"], start, end, 3, 1))
            words = entry["caption"].split()
            count = max(1, ceil(len(entry["caption"]) / 87))
            parts = [" ".join(words[len(words)*k//count:len(words)*(k+1)//count]) for k in range(count)]
            offset = start
            size = sum(map(len, parts))
            for part in parts:
                next_time = offset+(end-start)*len(part)/size
                lines.extend([f"{stamp(offset)} --> {stamp(next_time)}", textwrap.fill(part, 48), ""])
                offset = next_time
            when = end + .32
        when += .36
    starts["hook"] = 0
    total = round(when + 2.25, 3)
    subprocess.run([sys.executable, str(HERE / "score.py"), str(total), json.dumps(list(starts.values())),
                    json.dumps(speech_times)], cwd=HERE, check=True)
    clips.append(audio("score", "score.wav", 0, total, 4, .75))
    return total, starts, cues, "".join(clips), "\n".join(lines)

def stamp(seconds):
    minutes, rest = divmod(round(seconds*1000), 60000)
    sec, ms = divmod(rest, 1000)
    return f"00:{minutes:02}:{sec:02}.{ms:03}"

def audio(id, src, start, end, track, volume):
    return (f'<audio id="{id}" class="clip" data-start="{start}" data-duration="{end-start:.3f}" '
            f'data-track-index="{track}" data-volume="{volume}" src="assets/audio/{src}"></audio>')

def scene(id, inner, extra=""):
    return f'<section id="{id}" class="plane {extra}">{inner}</section>'

def title(kicker, headline, description, class_name="wide"):
    return (f'<div class="{class_name}"><div class="kicker">{kicker}</div><h2>{headline}</h2>'
            f'<p>{description}</p></div>')

def marker(i):
    return i % 30 + .5, i // 30 + .5

def svg_path(nodes):
    return " ".join(("M" if i==0 else "L")+f"{x:.1f} {y:.1f}" for i,(x,y) in enumerate(map(marker,nodes)))

def verify_paths(grid, paths, optimal_length):
    for nodes in paths:
        if len(nodes) != optimal_length:
            raise ValueError("Captured route differs from the verified shortest length")
        if grid[nodes[0]] != "S" or grid[nodes[-1]] != "G" or len(set(nodes)) != len(nodes):
            raise ValueError("Invalid endpoints or repeated cells in captured path")
        if any(grid[i]=="#" for i in nodes) or any(abs(a%30-b%30)+abs(a//30-b//30)!=1 for a,b in itertools.pairwise(nodes)):
            raise ValueError("Captured path crosses a wall or skips a cell")

def board(id, grid, routes):
    walls = "".join(f"M{i%30} {i//30}h1v1h-1z" for i,c in enumerate(grid) if c=="#")
    guides = "".join(f"M{i} 0v30M0 {i}h30" for i in range(1,30))
    x,y=marker(grid.index("S"))
    u,v=marker(grid.index("G"))
    paths="".join(f'<path id="{name}" class="path {color}" pathLength="1" d="{svg_path(nodes)}"/>' for name,color,nodes in routes)
    return f'''<div id="{id}" class="pane bay {'second' if id=='board-secondary' else ''}">
    <div class="pane-head"><span><i></i><span class="board-title">{'Sapient HRM' if id=='board-main' else 'LoopedWSP'}</span></span><b>30 × 30 solve</b></div>
    <svg viewBox="-1.1 -1.1 32.2 32.2" aria-label="Recorded maze and verified route">
      <path class="board-glow" d="M0 0h30v30H0z"/><path class="board-open" d="{guides}"/><path class="board-walls" d="{walls}"/>
      {paths}<rect class="start" x="{x-.28}" y="{y-.28}" width=".56" height=".56" rx=".07"/>
      <rect class="goal" x="{u-.28}" y="{v-.28}" width=".56" height=".56" rx=".07"/><circle class="cursor" r=".34"/>
    </svg><div class="board-summary"><span class="route-meta">Waiting for assignment</span><span class="route-chip">TRACE</span></div></div>'''

def occurrence(model, arm, color):
    cv, n = arm["conversions"], arm["exposures"]
    rate = 100*cv/n
    return f'''<div class="score-row"><div><div class="name">{model}</div><span class="row-name">{cv} / {n} VERIFIED</span></div>
       <div><div class="score-bar"><div class="score-fill" style="--value:{rate:.3f}%;--color:{color}">{rate:.2f}%</div></div>
       <div class="score-micro"><span>p95 {arm["p95_ms"]/1000:.2f} s</span><span>{arm["rescues"]} rescues</span></div></div></div>'''

def trace(label, arm):
    return f'''<div class="stat"><span>{label} · identical LoopedWSP</span><strong>{arm["conversions"]}/{arm["exposures"]}</strong>
    <small>Verified solves</small><svg viewBox="0 0 700 70" preserveAspectRatio="none">
    <path class="axisline" d="M0 57h700"/><path class="signalline" pathLength="1" d="M0 55H108l13-13 12 19 20-42 17 36h218l11-9 16 15 19-45 26 39h240"/></svg></div>'''

def block(label, value, extra="", message=""):
    return (f'<div class="release-block {extra}"><span class="caption">{label}</span><b>{value}</b>'
            f'{f"<p>{message}</p>" if message else ""}</div>')

def decision_state(id, inner):
    return f'<section id="{id}-decision" class="decision-state">{inner}</section>'

def decision_names():
    return [
        title("Native Bayesian results","Read the evidence.","Flagsmith computed lift from exposure and verified-solve events."),
        title("Approved rollout","Promote on the next request.","The approved CLI change completed the experiment in Flagsmith."),
        title("Strict-latency segment","Keep the faster route.","The winner serves standard traffic. Flagsmith still applies the latency override."),
    ]

def cohort_picture():
    with (EVIDENCE / "ab-receipts.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    colors = {"wsp":"#cafc86", "hrm":"#8fc4ff", "rescue":"#eba76e"}
    tiles = "".join(f'<rect class="tile" x="{i%40*27}" y="{i//40*16}" width="21" height="10" rx="2" fill="{colors[r["served"]]}"/>' for i,r in enumerate(rows))
    return f'<svg viewBox="0 0 1080 330" aria-label="800 measured request outcomes in sequence">{tiles}</svg>'

def visuals():
    maze = read(ASSETS / "maze.json")
    grid = maze["grid"]
    fixture = read(HERE / "request-paths.json")
    paths = fixture["path_indices"]
    verify_paths(grid, paths, len(maze['path']))
    chosen = fixture["paths_by_shot"]
    aa = read(EVIDENCE / "aa-summary.json")
    ab = read(EVIDENCE / "ab-summary.json")
    native = read(EVIDENCE / "ab-native-results.json")["payload"]["metrics"][0]["inference"]["weight_written"]
    activated = read(EVIDENCE / "media/active-requests.json")
    arena = read(EVIDENCE / "media/arena-match.json")
    before, after = [read(EVIDENCE / f"{when}-promotion.json") for when in ("before","after")]
    if before["boot"] != after["boot"] or before["puzzle"] != after["puzzle"]:
        raise ValueError("Promotion receipts disagree on the process or puzzle")
    promoted = read(EVIDENCE / "promotion.json")
    sla = [v for v in read(EVIDENCE / "sla-routing.json")["readbacks"] if v.get("served")]
    footprint = read(EVIDENCE / "cli-token-footprint.json")

    intro = (
        scene("intro-benchmark", title("Open-source model experimentation","Win the<br>benchmark.","", "copy hero-copy"))
        + scene("intro-request", title("Open-source model experimentation","Miss the<br><span class='accent'>request.</span>","", "copy hero-copy"))
        + scene("intro-brand",title("Powered by self-hosted Flagsmith","Maze Relay","Release control for live model inference.", "copy hero-copy"))
    )
    run_copy = title("Request playback","One request.<br><span class='accent'>One route.</span>",
                     "HRM and LoopedWSP behind the same inference endpoint.", "copy")
    arena_copy = title("Head-to-head replay","One board.<br><span class='accent'>Two models.</span>",
                       "The scorecard stays separate. Arena runs emit zero experimental exposures.", "copy")
    run = scene("run",f'''
      <div id="run-copy" class="runstate">{run_copy}<div class="request-chain">
      <div class="chain-row" id="chain-identity"><em>IDENTITY</em> Registered participant</div>
      <div class="chain-row" id="chain-route"><em>FLAGSMITH</em> <span id="variant-label">control → hrm</span></div>
      <div class="chain-row" id="chain-verifier"><em>VERIFIER</em> Valid shortest path</div></div></div>
      <div id="arena-copy" class="runstate">{arena_copy}<div class="request-chain">
      <div class="chain-row"><em>MATCH WINNER</em> Sapient HRM</div><div class="chain-row"><em>MEASURED</em> Inference time</div></div></div>
      {board("board-main",grid,[("trace-hrm","blue-path",paths[chosen["control"]]),
        ("trace-wsp","",paths[chosen["candidate"]]),("trace-arena-hrm","blue-path",paths[chosen["arena"]["hrm"]])])}
      {board("board-secondary",grid,[("trace-arena-wsp","",paths[chosen["arena"]["wsp"]])])}''')
    aa_graphics = scene("aa",title("A/A calibration","Prove the measurement.","Two participant cohorts ran the same LoopedWSP adapter.")+
       '<div class="stats">'+''.join(trace(label,a) for label,a in zip(("CONTROL","REPLICA"),aa["arms"]))+
       f'</div><div class="integrity"><b>{aa["probability"]:.0%} win probability</b><span>Ledger reconciled</span><span>{aa["excluded"]} exclusions</span></div>')
    cohort=scene("cohort",title("Held-out test","Send 800 real inference requests.","One unique maze per simulated participant. The deadline was set in advance.")+
      '<div class="cohort"><div><strong>800</strong><p>held-out mazes<br>20 s request deadline</p></div><div>'+cohort_picture()+'''
      <div class="ab-key"><span><i style="--key:#8fc4ff"></i>HRM verified</span><span><i style="--key:#cafc86"></i>LoopedWSP verified</span><span><i style="--key:#eba76e"></i>Rescue</span></div></div></div>''')
    ab_graphics=scene("ab",title("Measured A/B result","More verified solves.","LoopedWSP led on completion rate. HRM led on p95 latency.")+
      '<div class="score-view"><div class="score-head"><span class="row-name">TIMELY VERIFIED RATE</span><div class="ticks">'+"".join(f"<span>{k}%</span>" for k in (0,25,50,75,100))+"</div></div>"+
      occurrence("Sapient HRM",ab["arms"][0],"#94c7ff")+occurrence("LoopedWSP",ab["arms"][1],"#d6ff89")+
      f'<div class="abs-gain"><strong>+{ab["absolute_gain_pp"]:.2f} pp</strong><span>Observed absolute gain · 800 receipts reconciled</span></div></div>')
    setup=scene("setup",title("Native configuration","Start at zero. Choose the event.",
          "Flagsmith owns the eligible segment, keyed variant and allocation.")+
          '<article class="pane decision-card flag-slot">'+dashboard.setup()+'</article>')
    native_card=decision_state("native",dashboard.analysis(ab,native))
    release_card=decision_state("release",dashboard.release(ab,promoted["approved_change"],after["boot"]))
    sla_card=decision_state("sla",dashboard.segment(sla[0],sla[1]))
    decision = ('<div id="decision-shell" class="decision-shell">' +
        "".join(scene(id,t) for id,t in zip(("native","release","sla"),decision_names()))+
        '<article class="pane decision-card flag-slot"><div class="decision-content">'+native_card+release_card+sla_card+
        '</div></article></div>')
    safety=scene("safety",title("Safety rehearsal","Contain the affected cohort.","The local rehearsal exercised the segment and global stop with real requests.")+'''
      <div class="safety-stage"><svg class="safety-svg" viewBox="0 0 1652 440" preserveAspectRatio="none" aria-hidden="true">
      <path class="network" pathLength="1" d="M310 221H770 M950 221H1040 C1130 221 1090 153 1240 153 H1420"/>
      <path class="network warm" pathLength="1" d="M950 221H1040 C1130 221 1090 296 1240 296 H1420"/>
      <circle r="6" class="packet sentinel-packet"/><circle r="6" class="packet rescue-packet"/></svg>'''+
      block("INCOMING REQUEST","Participant")+block("FLAGSMITH SEGMENT","Shift guardrail","threshold")+
      '<div class="sla-options">'+block("CLEAN","Model served","clean")+block("SHIFTED","Verified rescue","shifted")+
      '</div><div class="stopstrip"><b>GLOBAL STOP</b> One flag bypasses model dispatch for all cohorts.</div></div>')
    raw, compact = [footprint[k]["tokens"] for k in ("unfiltered", "projected")]
    tool=scene("agent",title("Track 04 · Flagsmith Agent Skill","From evidence to approved change.",
                "A complete release job using the native CLI v2 and API.")+"""
      <div class="tools-stage workflow-tools"><div class="pane terminal"><div class="pane-head"><span><i></i>Model rollout skill</span><b>CLI v2</b></div>
      <div class="content"><div class="term-line"><b>$</b> python -m ops.agent inspect</div>
      <div class="term-line"><b>$</b> python -m ops.rollout promote</div>
      <div class="term-line status-line">Approval required · stale approval refused</div>
      <div class="term-line">Apply reviewed digest → verify serving</div></div></div>
      <div class="tool-steps"><div><b>01</b> Inspect native evidence</div><div><b>02</b> Plan the flag change</div>
      <div><b>03</b> Ask for approval</div><div><b>04</b> Verify the same-boot route</div></div></div>""")
    tokens=scene("tokens",title("Measured context cost","431 → 144 tokens.",
             "One native scorecard read. Identical arm counts, conversions and inference.")+f"""
      <div class="tools-stage token-demo"><div class="pane terminal"><div class="pane-head"><span><i></i>Flagsmith API · CLI v2</span><b>--jq projection</b></div>
      <div class="content"><div class="term-line"><b>$</b> python -m ops.agent footprint</div>
      <div class="term-line">full response &nbsp;&nbsp; {footprint["unfiltered"]["bytes"]:,} bytes</div>
      <div class="term-line">projected &nbsp;&nbsp;&nbsp;&nbsp;&nbsp; {footprint["projected"]["bytes"]:,} bytes</div>
      <div class="term-line status-line">facts_equal = true</div></div></div>
      <div class="token-side"><span class="caption">o200k_base · serialized tool output</span>
      <div class="token-row"><div class="token-track"><i style="--value:100%;--color:#94c7ff"></i></div><span>{raw}</span></div>
      <div class="token-row"><div class="token-track"><i style="--value:{100*compact/raw:.4f}%;--color:#d6ff89"></i></div><span>{compact}</span></div>
      <div class="saving">−{footprint["saved_percent"]:.1f}%</div><div class="tokens-note">Tool-response tokens for this read</div></div></div>""")
    reuse=scene("reuse",title("Track 03 · Self-hosted release harness","Bring your own model.",
               "One local stack with an explicit task contract.")+"""
      <div class="tools-stage reuse-demo"><div class="pane terminal"><div class="pane-head"><span><i></i>Local Compose stack</span><b>Linux / amd64</b></div>
      <div class="content"><div class="term-line"><b>$</b> docker compose up -d --build</div>
      <div class="term-line">flagsmith &amp; task processor</div><div class="term-line">postgres · connected warehouse</div>
      <div class="term-line">maze-relay · FastAPI model workers</div></div></div>
      <div class="tool-steps"><div><b>01</b> Model adapter</div><div><b>02</b> Independent verifier</div>
      <div><b>03</b> Fallback policy</div><div><b>04</b> Keyed Flagsmith value</div></div></div>""")
    close=scene("close",'''<div class="copy hero-copy"><div class="kicker">Open source · Flagsmith</div><h2>Maze Relay.</h2>
      <p>Ship the model that earns the traffic.</p><div class="command">docker compose up -d --build</div>
      <div class="link">github.com/LE-TAPU-KOKO/maze-relay</div></div>''')
    motion_data={"capture":activated,"arena":arena,"arenaSteps":len(paths[chosen["arena"]["hrm"]])-1,"runSteps":len(paths[chosen["control"]])-1}
    return intro+run+setup+aa_graphics+cohort+ab_graphics+decision+safety+tool+tokens+reuse+close, motion_data

def main():
    total, starts, cues, audio_clips, captions = make_audio(read(HERE / "timeline.json"))
    if total >= 180:
        raise ValueError("Submission film must be under three minutes")
    stage, observed = visuals()
    data=json.dumps({"total":total,"starts":starts,"cues":cues,"observed":observed},ensure_ascii=False)
    html=f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Maze Relay | Routing in motion</title>
    <link rel="stylesheet" href="motion.css"><link rel="stylesheet" href="flagsmith.css"><script src="assets/vendor/gsap.min.js"></script></head><body>
    <main id="root" data-composition-id="main" data-width="1920" data-height="1080" data-duration="{total:.3f}" data-start="0">
    <div class="backdrop"></div><div class="grain"></div>
    <video muted playsinline id="intro-film" class="clip hero-video" data-start="0" data-duration="13.000" data-track-index="1" data-has-audio="false" src="assets/maze-cinema.mp4"></video>
    <video muted playsinline id="exit-film" class="clip hero-video" data-start="{total-7:.3f}" data-duration="7.000" data-media-start="6.000" data-track-index="1" data-has-audio="false" src="assets/maze-cinema.mp4"></video>
    <div class="hero-shade" id="camera-shade"></div>
    <header class="brandbar"><img src="assets/mark.svg" alt=""><span>Maze Relay</span><aside id="section-name">MODEL RELEASE</aside></header>
    <div class="stage">{stage}</div><div class="sweep"></div>
    <footer class="foot"><span id="foot-note">Powered by self-hosted Flagsmith</span><div class="meter"><div class="meter-fill"></div><i class="meter-dot"></i></div></footer>
    {audio_clips}
    <script id="film-data" type="application/json">{data}</script><script src="motion.js"></script></main></body></html>'''
    (HERE / "index.html").write_text(html, encoding="utf8")
    (HERE / "captions.vtt").write_text(captions, encoding="utf8")
    print(f"Master {total:.1f} seconds", [(k,round(v,1)) for k,v in starts.items()])

if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--prepare", type=Path, metavar="MAZE_TRAIN_CSV")
    args=parser.parse_args()
    if args.prepare:
        prepare(args.prepare)
    else:
        main()
