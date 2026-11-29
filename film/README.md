# Maze Relay launch film

This is the editable source for the [119-second launch film](../evidence/maze-relay-demo.mp4). HyperFrames renders the timeline, GSAP choreographs the screen moves and charts, and Three.js renders the opening and closing shots. The browser footage comes from the original running experiment, the separate arena and the post-promotion latency routing check. The charts read committed experiment results. The score and sound accents are generated locally. Kokoro provides the narration.

## Rebuild

Use Node.js 24, Python 3.12, FFmpeg with libx264, NumPy, and Playwright Chromium. The Three.js stage uses a pinned Maze-Hard training fixture. Use the checkout's cached fixture or acquire it with the root artifact downloader first.

```sh
npm ci --prefix film
python -m playwright install chromium
python film/assemble.py --prepare .local/references/maze-30x30/train.csv
python film/voice.py
python film/render_maze.py
python film/assemble.py
cd film
npm run check -- --json
npm run preview
npm run render -- -f 30 -q looks -o renders/maze-relay-master.mp4
ffmpeg -i renders/maze-relay-master.mp4 -i captions.vtt -map 0:v -map 0:a -map 1:s -c:v copy -c:a aac -af loudnorm=I=-16:TP=-1.5:LRA=8 -c:s mov_text -metadata:s:s:0 language=eng -movflags +faststart ../evidence/maze-relay-demo.mp4
```

Edit narration in `script.json`, the motion and shot order in `assemble.py`, and the camera in `maze.mjs`. Delete generated crops under `assets/cuts` after changing their framing or length. The source recordings are under [evidence/media](../evidence/media). Open the local HyperFrames preview to inspect the complete sequence before encoding. The standalone captions are copied from `captions.vtt`.
