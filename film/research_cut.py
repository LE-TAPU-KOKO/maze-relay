"""Prepare the editable, evidence-backed research motion cut."""
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import subprocess
from threading import Thread
import wave

from playwright.sync_api import sync_playwright

FILM = Path(__file__).resolve().parent
ROOT = FILM.parent
OUTPUT = ROOT / ".local" / "video" / "research-cut"
ASSETS = OUTPUT / "assets"
SCRIPT = [
    (0.35, "Your next model is going live. Benchmarks tell an M L platform team what might work. Live evidence tells them who to protect."),
    (8.75, "Our simulator submits one input within each real fifteen minute window. Flagsmith assigns the model. A separate verifier scores its output."),
    (18.25, "Open any paired match and see both outcomes. Serving experiments expose each eligible request to one model, so the metrics stay clean."),
    (27.25, "Contain the affected segment, keep the strict latency lane, and check the next request. Maze Relay is release control for model inference."),
]


def voice(item):
    i, (start, words) = item
    model = FILM / "node_modules/.bin" / ("hyperframes.cmd" if os.name == "nt" else "hyperframes")
    cue = ASSETS / f"voice-{i}.wav"
    script = cue.with_suffix(".txt")
    if not cue.exists() or not script.exists() or script.read_text(encoding="utf-8") != words:
        script.write_text(words, encoding="utf-8")
        subprocess.run([str(model), "tts", "-v", "am_michael", "-s", "1.24", "--text-file", str(script), "-o", str(cue)],
                       cwd=FILM, stdout=subprocess.DEVNULL, check=True)
    with wave.open(str(cue), "rb") as audio:
        duration=audio.getnframes()/audio.getframerate()
    return f'<audio id="voice-{i}" class="clip" data-start="{start}" data-duration="{duration:.4f}" data-track-index="2" src="assets/{cue.name}"></audio>'


def screenshot():
    server=ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=ROOT/"web"))
    Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch()
            page=browser.new_page(viewport={"width":1320,"height":930},device_scale_factor=1.5)
            page.goto(f"http://127.0.0.1:{server.server_port}/#evaluation/reference-v1")
            page.get_by_text("12 recorded problems",exact=False).wait_for()
            page.add_style_tag(content="""
                #edition-case-browser td, #edition-case-browser th {font-size: 23px; padding: 18px}
                #edition-case-browser tbody tr:nth-child(n+6) { display: none }
                #edition-case-browser .case-toolbar {padding: 20px}
                #edition-case-browser .case-toolbar p {font-size: 23px}
            """)
            page.locator("#edition-case-browser").scroll_into_view_if_needed()
            page.locator("#edition-case-browser").screenshot(path=str(ASSETS/"bench.png"))
            browser.close()
    finally:
        server.shutdown()


def prepare():
    ASSETS.mkdir(parents=True,exist_ok=True)
    for source, dest in [
        ("film/node_modules/gsap/dist/gsap.min.js","gsap.js"), ("web/mark.svg","mark.svg"),
        ("web/fonts/barlowsemicondensed.ttf","barlow.ttf"), ("web/fonts/inter.ttf","inter.ttf"),
        ("web/fonts/ibmplexmono.ttf","mono.ttf")
    ]:
        shutil.copyfile(ROOT/source, ASSETS/dest)
    screenshot()
    library=json.loads((ROOT/"web/data/cases/reference-v1-00.json").read_text())
    match=next(item for item in library if item["winner"]=="wsp")
    arm=next(item for item in match["arena"] if item["model"]=="wsp")
    receipt={"grid":match["grid"],"path":arm["path"]}
    traffic=json.loads((ROOT/"evidence/paced-traffic-snapshot.json").read_text())
    event=next(item for item in traffic["recent"] if item["position"]==0 and item["state"]=="accepted")
    slots={"__REPLAY__":json.dumps(receipt,separators=(",",":")), "__VARIANT__":"LoopedWSP" if event["assigned"]=="wsp" else "Sapient HRM",
           "__RESULT__":f'{event["reason"].replace("_"," ")} · {event["ms"]:,.0f} ms'}
    with ThreadPoolExecutor(max_workers=2) as pool:
        slots["__AUDIO__"]="\n".join(pool.map(voice,enumerate(SCRIPT)))
    text=(FILM/"research-cut.html").read_text(encoding="utf-8")
    for key,value in slots.items():
        text=text.replace(key,value)
    (OUTPUT/"index.html").write_text(text,encoding="utf-8")
    print(OUTPUT)


if __name__=="__main__":
    prepare()
