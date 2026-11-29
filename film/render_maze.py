"""Render the Three.js scene deterministically through a Chromium camera."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import subprocess
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent

class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

server=ThreadingHTTPServer(("127.0.0.1",0),partial(Handler,directory=HERE))
Thread(target=server.serve_forever,daemon=True).start()
target=HERE / "assets/maze-cinema.mp4"
process=subprocess.Popen(["ffmpeg","-v","error","-y","-f","image2pipe","-framerate","30","-c:v","mjpeg","-i","pipe:0",
                          "-c:v","libx264","-preset","veryfast","-crf","17","-pix_fmt","yuv420p",str(target)],
                         stdin=subprocess.PIPE)
try:
    with sync_playwright() as p:
        browser=p.chromium.launch(args=["--enable-unsafe-swiftshader","--use-gl=angle","--use-angle=swiftshader"])
        page=browser.new_page(viewport={"width":1280,"height":720})
        page.on("pageerror",lambda error: print(error,flush=True))
        page.goto(f"http://127.0.0.1:{server.server_port}/maze.html")
        page.wait_for_function("typeof window.drawFrame==='function'")
        for frame in range(390):
            page.evaluate("t=>drawFrame(t)",frame/30)
            process.stdin.write(page.screenshot(type="jpeg",quality=93,timeout=120000))
            if frame%90==0:print("Three.js frame",frame,flush=True)
        browser.close()
finally:
    process.stdin.close()
    server.shutdown()
if process.wait():raise SystemExit("Three.js video encoding failed")
