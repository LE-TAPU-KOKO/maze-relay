# Maze Relay launch film

This is the editable source for the [2:38 launch film](../evidence/maze-relay-demo.mp4). HyperFrames renders one continuous composition. GSAP animates the verified routes, study outcomes, Bayesian interval and release policy. Three.js supplies the opening and closing camera moves. Kokoro provides the narration. The Flagsmith experiment layout, Analysis scorecard and Segment Overrides drawer are rebuilt from the archived 2.295.2 captures. The dedicated token comparison uses the recorded 431 and 144 token payloads.

Every experiment, scorecard and routing view in the film is redrawn. `request-paths.json` contains redacted path indices exported from the original local request ledger. It references the published request IDs and omits raw grids, private identities and credentials. The matching Maze-Hard fixture is loaded by its hash and verified before animation. Route drawing is paced for the edit. The labeled latency values come from the original requests. The [original recordings and captures](../evidence/media) remain independently available.

## Rebuild

Use Node.js 24, Python 3.12, FFmpeg with libx264, NumPy, and Playwright Chromium. Fetch the pinned Maze-Hard training CSV with the root artifact downloader or use the cached copy.

```sh
npm ci --prefix film
python -m playwright install chromium
python -m film.assemble --prepare .local/references/maze-30x30/train.csv
python film/voice.py
python film/render_maze.py
python -m film.assemble
cd film
npm run check -- --json
npm run preview
npm run render -- -f 30 -q looks --strict -o renders/maze-relay-submission.mp4
ffmpeg -i renders/maze-relay-submission.mp4 -i captions.vtt -map 0:v -map 0:a -map 1:s -c:v copy -c:a aac -af loudnorm=I=-16:TP=-1.5:LRA=8 -c:s mov_text -metadata:s:s:0 language=eng -movflags +faststart ../evidence/maze-relay-demo.mp4
```

Edit narration in `script.json`, choreography in `motion.js`, visual components in `assemble.py` and `motion.css`, and the bookend camera in `maze.mjs`. The optional `export_paths.py` script regenerates the redacted path indices from the original local ledger. The checked-in fixture is sufficient to render the film. Copy `captions.vtt` to `evidence/walkthrough.vtt` to update the standalone captions.


## Research update cut

`python -m film.research_cut` prepares a 36-second research cut under `.local/video/research-cut` using the real benchmark viewer and a verified replay. The route, assignment, and time come from saved evidence. The screen and narration identify the arrival as simulated. The opening addresses model release teams and the ending explains how they can protect a segment, use verified rescue and confirm recovery.

To render, run the pinned HyperFrames CLI from that output directory with `check --json`, then `render -f 30 -q looks -o research-cut.mp4`. The editable composition is [research-cut.html](research-cut.html). The original submitted film remains the historical 2:38 cut.

[Watch the 36-second research cut](../evidence/maze-relay-research-cut.mp4).

## Universal workspace cut

The [2:50 cut](../evidence/maze-relay-universal-launch.mp4) explains why release teams need a reproducible case, a verifier, and a serving decision. It shows the workspace captures, an animated verified route, the original native Flagsmith Bayesian panel, the scoped containment trace, and the 431 → 144 token proof. Read [captions](../evidence/universal-launch.vtt) alongside the editable [HTML](universal-launch.html) and [shot generator](universal-launch.py).

Build the frontend with `npm --prefix frontend ci` and `npm --prefix frontend run build`. Install the film dependencies as above and run `python film/universal-launch.py`. From `.local/video/universal-launch`, run the repository-pinned HyperFrames CLI with `render -f 30 -q looks --strict -o universal-launch-motion.mp4`. The generator renders the product locally from published evidence and writes the caption track. The original 2:38 submission remains available.
