"""Measure the render pipeline's output audio offset (sound-design §4.6): cross-correlate sharp
SFX originals with the no-music render's audio around their planned start.

Run: uv run --no-project --with librosa --with scipy --python 3.11 analysis/output_offset.py RENDER.wav SFX.json
"""

import json
import sys

import librosa
import numpy as np
from scipy.signal import correlate

SR = 48000
render, _ = librosa.load(sys.argv[1], sr=SR, mono=True)
table = json.load(open(sys.argv[2]))
probes = [s for s in table if any(k in s["label"] for k in ("click", "thump", "stamp", "impact"))]
results = []
quality = []
for s in probes:
    src, _ = librosa.load(f"public/{s['src']}", sr=SR, mono=True)
    src = src[: int(0.35 * SR)] * s["volume"]
    planned = s["from"] / 30
    lo = int((planned - 0.25) * SR)
    seg = render[lo : lo + int(0.85 * SR)]
    c = correlate(seg, src, mode="valid")
    energy = np.convolve(seg**2, np.ones(len(src)), mode="valid")
    # Near-silent windows would divide by ~0 and win spuriously: ignore windows below 5% of the
    # loudest one.
    ncc = np.where(energy > 0.05 * energy.max(), c / (np.sqrt(energy) * np.linalg.norm(src) + 1e-12), 0.0)
    k = int(np.argmax(ncc))
    measured = (lo + k) / SR
    off_f = (measured - planned) * 30
    results.append(off_f)
    quality.append(float(ncc[k]))
    print(f"{s['label']:<40} planned {planned:7.3f}s measured {measured:7.3f}s  offset {off_f:+.2f}f  ncc {ncc[k]:.2f}")
good = [r for r, q in zip(results, quality) if q >= 0.6]
print(f"probes with ncc >= 0.6: {[round(g, 2) for g in good]}")
print(f"median offset {np.median(results):+.2f}f, spread {np.ptp(results):.2f}f over {len(results)} probes")
