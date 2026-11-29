"""Render separate narration cues so picture, captions, and sound share one clock."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import os
import wave

HERE = Path(__file__).resolve().parent
AUDIO = HERE / "assets/audio"
AUDIO.mkdir(parents=True, exist_ok=True)
COMMAND = HERE / "node_modules/.bin" / ("hyperframes.cmd" if os.name == "nt" else "hyperframes")
SCRIPT = json.loads((HERE / "script.json").read_text(encoding="utf8"))

def render(item):
    ix, (chapter, caption, speech) = item
    stem = AUDIO / f"voice-{ix:02}"
    wav = stem.with_suffix(".wav")
    txt = stem.with_suffix(".txt")
    previous=txt.read_text(encoding="utf8") if txt.exists() else ""
    if previous != speech or not wav.exists():
        txt.write_text(speech, encoding="utf8")
        subprocess.run([str(COMMAND), "tts", "-v", "am_michael", "-s", "1.21", "--text-file", str(txt), "-o", str(wav)],
                       cwd=HERE, check=True, stdout=subprocess.DEVNULL)
    with wave.open(str(wav), "rb") as source:
        duration = source.getnframes() / source.getframerate()
    return {"chapter": chapter, "caption": caption, "media": wav.name, "speechDuration": round(duration, 4)}

with ThreadPoolExecutor(max_workers=3) as workers:
    data = list(workers.map(render, enumerate(SCRIPT)))
(HERE / "timeline.json").write_text(json.dumps(data, indent=2), encoding="utf8")
print("Narration", round(sum(d["speechDuration"] for d in data),1), "seconds")
