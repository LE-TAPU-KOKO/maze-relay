"""Compose a 170-second motion demo using measured editions and the actual workspace."""
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import html
import json
import os
from pathlib import Path
import shutil
import subprocess
import textwrap
from threading import Thread
import wave

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUTPUT = ROOT / ".local/video/universal-launch"
ASSETS = OUTPUT / "assets"
CLI = HERE / "node_modules" / ".bin" / ("hyperframes.cmd" if os.name == "nt" else "hyperframes")

SCENES = [
    (0, 17, "01 · MODEL RELEASES", "Find the failure. Then ship.", "explore",
     "A better benchmark score is only the beginning. A release team still needs to know where the candidate can serve safely, and which case broke when it failed. Maze Relay connects verified model outputs to a controlled live rollout."),
    (17, 23, "02 · EVALUATION WORKSPACE", "Bring your own task.", "studio",
     "A researcher writes a versioned task and seals its input cases, model revisions, and deadline. The worker gets the input. The evaluator keeps the reference answer and independently verifies the result. The same runner handles paths through a maze, legal Hanoi moves, and routing customer questions."),
    (40, 23, "03 · MAZE-HARD CHECKPOINTS", "Four checkpoints. Same inputs.", "maze",
     "Here are twelve shared Maze-Hard cases. Original Looped W S P, its separately authored nine hundred twenty-eight weight checkpoint, and Energy-Based Reasoner each solved twelve. H R M solved ten. This is a small paired sample. Each result links to the input, the run, and its verifier verdict."),
    (63, 22, "04 · CASE REPLAY", "Inspect the actual output.", "arena",
     "Open one case, choose the models, and scrub their outputs. Failed models keep their verdict and latency. A verified path appears only when the model actually returned one. Arena and benchmark mode give each model the same problem. They do not produce serving experiment exposures."),
    (85, 21, "05 · BEYOND PUZZLES", "One runner. A different problem.", "intent",
     "Banking seventy-seven uses the same contracts. A word Naive Bayes model and a character centroid were fitted on the training split. On two hundred test requests, the character model verified one hundred sixty-six. The word model verified one hundred fifty-one. The native Banking studies are separate drafts."),
    (106, 22, "06 · NATIVE FLAGSMITH", "Connect proof to a release.", "control",
     "In the completed maze release, native Flagsmith assigned the variants. The verifier sent an occurrence for a valid output within budget. The independent ledger reconciled eight hundred exposures. In the new Control Room, the same native readback links eligibility, rollout, and the scorecard."),
    (128, 23, "07 · SAFETY AND TRAFFIC", "Protect the affected cohort.", "drill",
     "In this recorded containment drill a Flagsmith rule intercepted the shifted case. The independent solver rescued it, while the clean sentinel kept its assigned model on the same boot. The paced test sends explicitly simulated dataset traffic, at a seeded time within each real fifteen-minute window."),
    (151, 19, "08 · OPERATE THROUGH THE CLI", "Ship with a way back.", "end",
     "The operator workflow uses a scoped preview, a reviewed digest, and a native readback. A compact projection keeps the evidence to one hundred forty-four tokens in the recorded fixture. Explore the benchmarks, play a case, and see exactly what the rollout depended on. This is Maze Relay."),
]


def copy_assets():
    for source, name in [
        (HERE/"node_modules/gsap/dist/gsap.min.js","gsap.js"), (ROOT/"web/mark.svg","mark.svg"),
        (ROOT/"web/fonts/inter.ttf","inter.ttf"), (ROOT/"web/fonts/barlowsemicondensed.ttf","barlow.ttf"),
        (ROOT/"web/fonts/ibmplexmono.ttf","mono.ttf"),
        (ROOT/"evidence/media/bayesian-analysis.png","native-analysis.png"),
    ]:
        shutil.copyfile(source,ASSETS/name)


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def frames():
    server=ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=ROOT/"web"))
    Thread(target=server.serve_forever,daemon=True).start()
    url=f"http://127.0.0.1:{server.server_port}/workspace/"
    try:
        with sync_playwright() as browser:
            window=browser.chromium.launch()
            page=window.new_page(viewport={"width":1400,"height":920},device_scale_factor=1.5,
                                 reduced_motion="reduce")
            shots=[
                ("explore","","Benchmark catalog",".hero"),
                ("studio","#view=studio","Task Studio",".studio"),
                ("maze","#view=benchmark&edition=maze-checkpoint-matrix","Maze-Hard",".leaderboard"),
                ("arena","#view=arena&edition=maze-checkpoint-matrix","Arena",".compare-main"),
                ("intent","#view=benchmark&edition=banking-intent","Banking77",".leaderboard"),
                ("control","#view=control","Control Room",".compare-main"),
                ("drill","#view=control","Containment replay",".control-drill"),
            ]
            for name,fragment,heading,part in shots:
                page.goto(url+fragment)
                page.get_by_role("heading",name=heading,exact=True).wait_for()
                if name=="studio":
                    page.get_by_role("button",name="Load example template").click()
                if name=="control":
                    page.get_by_role("button",name="A/B · Maze release completed").click()
                    page.get_by_text("Ledger reconciled").wait_for()
                if name=="drill":
                    page.get_by_role("button",name="shifted identity contained",exact=False).click()
                    page.get_by_text("segment override",exact=True).wait_for()
                element=page.locator(part)
                element.wait_for()
                page.wait_for_timeout(470)
                element.screenshot(path=str(ASSETS/(name+".png")),animations="disabled")
            window.close()
    finally:
        server.shutdown()


def narration(item):
    index, (_, duration, _, _, _, words) = item
    target=ASSETS/f"narration-{index}.wav"
    source=target.with_suffix(".txt")
    if not target.exists() or not source.exists() or source.read_text(encoding="utf-8")!=words:
        source.write_text(words,encoding="utf-8")
        subprocess.run([str(CLI),"tts","-v","am_michael","-s","1.20","--text-file",str(source),"-o",str(target)],
                       cwd=HERE,stdout=subprocess.DEVNULL,check=True)
    with wave.open(str(target),"rb") as reader:
        length=reader.getnframes()/reader.getframerate()
    if length>duration-.75:
        raise ValueError(f"Narration scene {index} needs more time ({length:.2f}s)")
    return target.name,length


def trace():
    edition=json.loads((ROOT/"web/data/eval/maze-checkpoint-matrix.json").read_text(encoding="utf-8"))
    case=edition["cases"][0]
    path=next(row["result"]["output"] for row in edition["receipts"]
              if row["model"]=="wsp" and row["result"]["case"]==case["id"] and row["result"]["verified"])
    def center(cell):
        return f"{cell%30+.5},{cell//30+.5}"
    walls="".join(f'<rect x="{i%30+.12}" y="{i//30+.12}" width=".76" height=".76" rx=".06"/>'
                  for i,symbol in enumerate(case["input"]) if symbol=="#")
    line=" ".join(map(center,path))
    return ('<div class="track-proof"><svg viewBox="0 0 30 30" role="img" aria-label="Recorded shortest path">'
            f'<g class="walls">{walls}</g><polyline class="verifier-path" pathLength="1" points="{line}"/>'
            f'</svg><span>LOOPEDWSP · {case["id"].upper()} · VERIFIED OUTPUT</span></div>')


def shot(index, image):
    if index == 0:
        return trace()
    if image == "end":
        return ('<div class="endcard"><div class="token-receipt"><b>431 → 144</b><small>Evidence response tokens · same facts</small></div>'
                '<img src="assets/mark.svg" alt=""><strong>Maze Relay</strong><span>maze-relay.vercel.app/workspace/</span></div>')
    detail = ('<figure class="native-proof"><img src="assets/native-analysis.png" alt="Native Flagsmith analysis">'
              '<figcaption>SELF-HOSTED FLAGSMITH · NATIVE BAYESIAN ANALYSIS</figcaption></figure>') if image == "control" else ""
    return f'<div class="product"><img src="assets/{image}.png" alt="Captured Maze Relay product view"></div>{detail}'


def captions(speech):
    def stamp(seconds):
        ms = round(seconds * 1000)
        return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02}.{ms%1000:03}"

    lines = ["WEBVTT", ""]
    for (start, _, _, _, _, words), (_, duration) in zip(SCENES, speech):
        pieces = textwrap.wrap(words, width=75, break_long_words=False)
        total = sum(map(len,pieces))
        cursor = start + .4
        for piece in pieces:
            end = cursor + duration * len(piece) / total
            lines.extend([f"{stamp(cursor)} --> {stamp(end)}", "\n".join(textwrap.wrap(piece,42)), ""])
            cursor = end
    (OUTPUT/"captions.vtt").write_text("\n".join(lines).rstrip()+"\n",encoding="utf-8")


def generate():
    ASSETS.mkdir(parents=True,exist_ok=True)
    copy_assets()
    frames()
    with ThreadPoolExecutor(max_workers=3) as pool:
        speech=list(pool.map(narration,enumerate(SCENES)))
    captions(speech)
    section=[]
    tracks=[]
    for index,(start,duration,tag,headline,image,words) in enumerate(SCENES):
        section.append(f'<section id="beat-{index}" class="clip beat" data-start="{start}" data-duration="{duration}" data-track-index="1">'
                       f'<div class="shot-title"><span>{html.escape(tag)}</span><h2>{html.escape(headline)}</h2></div>{shot(index,image)}'
                       f'<div class="timeline-progress"><i></i></div></section>')
        file,length=speech[index]
        tracks.append(f'<audio id="voice-{index}" class="clip" data-start="{start+.4}" data-duration="{length:.3f}" '
                      f'data-track-index="2" src="assets/{file}"></audio>')
    template=(HERE/"universal-launch.html").read_text(encoding="utf-8")
    (OUTPUT/"index.html").write_text(template.replace("__BEATS__","\n".join(section))
                                   .replace("__VOICE__","\n".join(tracks))
                                   .replace("__TIMING__",json.dumps([(x[0],x[1]) for x in SCENES])),encoding="utf-8")
    atomic={"scenes":[{"start":s,"duration":d,"evidence":asset,"narration":words} for s,d,_,_,asset,words in SCENES]}
    (OUTPUT/"shot-manifest.json").write_text(json.dumps(atomic,indent=2),encoding="utf-8")
    print(OUTPUT)


if __name__=="__main__":
    generate()
