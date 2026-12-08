"""Check every SFX is audible in the render (final-review A6): compare the expected peak (source
sample peak + gain) with the rendered audio's peak in the sound's window.

Run: uv run --no-project --with librosa --python 3.11 analysis/sfx_audibility.py RENDER.wav SFX.json
"""

import json
import sys

import librosa
import numpy as np

SR = 48000
render, _ = librosa.load(sys.argv[1], sr=SR, mono=True)
manifest = {a["file"]: a for a in json.load(open("public/audio/sfx/audio-manifest.json"))["assets"]}
table = json.load(open(sys.argv[2]))
print(f"render: peak {20 * np.log10(np.abs(render).max()):.1f} dBFS")
missing = 0
for s in table:
    a = manifest[s["src"].split("/")[-1]]
    expected = a["analysis"]["sample_peak_dbfs"] + 20 * np.log10(s["volume"])
    start = s["from"] / 30
    dur = min((s.get("durationInFrames") or 90) / 30, a["analysis"]["duration_seconds"])
    seg = render[int(start * SR) : int((start + dur) * SR) + int(0.05 * SR)]
    got = 20 * np.log10(np.abs(seg).max() + 1e-9)
    flag = "  <-- quiet" if got < expected - 6 else ""
    missing += bool(flag)
    if flag or "click" in s["label"] or "stamp" in s["label"]:
        print(f"{s['label']:<44} expected peak {expected:6.1f} dB, rendered {got:6.1f} dB{flag}")
print(f"{missing} of {len(table)} entries more than 6 dB under their expected peak")
