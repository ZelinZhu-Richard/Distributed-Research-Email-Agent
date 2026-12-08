"""Post-render beat check (music-beat-sync §5b). The two renders differ only by the music, so
their difference is the music exactly as it is heard in the film. Fit the grid's phase on it
(BPM is known) and compare each shot boundary with the nearest heard beat.

Run: uv run --no-project --with librosa --with scipy --python 3.11 analysis/postrender_beats.py WITH.wav WITHOUT.wav
"""

import json
import sys

import librosa
import numpy as np

SR = 48000
T = 0.491802
SOURCE_BEAT0 = -0.00075
OUTPUT_AUDIO_OFFSET_SEC = float(sys.argv[3]) if len(sys.argv) > 3 else 0.0
with_bgm, _ = librosa.load(sys.argv[1], sr=SR, mono=True)
without, _ = librosa.load(sys.argv[2], sr=SR, mono=True)
music = with_bgm[: len(without)] - without[: len(with_bgm)]
perc = librosa.effects.hpss(music)[1]
env = librosa.onset.onset_strength(y=perc, sr=SR, hop_length=256)
times = librosa.times_like(env, sr=SR, hop_length=256)
onsets = librosa.onset.onset_detect(onset_envelope=env, sr=SR, hop_length=256, units="time")

# Phase that puts the most onsets nearest the grid (BPM fixed by the source analysis).
cands = np.arange(-T / 2, T / 2, 0.0005)
def err(p):
    grid = p + np.arange(int(times[-1] / T)) * T
    d = np.array([np.min(np.abs(onsets - g)) for g in grid])
    hit = d < 0.05
    return hit.mean(), (np.abs(d[hit]).mean() if hit.any() else 1)
scores = [err(p) for p in cands]
best = max(range(len(cands)), key=lambda i: (round(scores[i][0], 3), -scores[i][1]))
phase = cands[best]
heard_beat0 = phase  # heard time of film beat 0
print(f"heard beat 0 at {heard_beat0 * 1000:+.1f} ms (designed {SOURCE_BEAT0 * 1000:+.1f} ms + offset {OUTPUT_AUDIO_OFFSET_SEC * 1000:.1f} ms); match {scores[best][0]:.3f}, mean {scores[best][1] * 1000:.1f} ms")

beats = [0, 8, 22, 26, 32, 41, 45, 53, 66, 70, 77, 84, 88, 92]
rows = []
for n in beats:
    cut = 0 if n == 0 else round((SOURCE_BEAT0 + OUTPUT_AUDIO_OFFSET_SEC + n * T) * 30)
    heard = (heard_beat0 + n * T) * 30
    rows.append((n, cut, heard, cut - heard))
    print(f"beat {n:>2}: cut at frame {cut:>5}, heard beat at {heard:8.2f}  error {cut - heard:+.2f}f")
errs = np.array([r[3] for r in rows])
print(f"max |error| {np.abs(errs).max():.2f}f, mean {errs.mean():+.2f}f (pass ≤3f, ideal ≤1.5f)")
json.dump({"heard_beat0_s": heard_beat0, "rows": rows}, open("analysis/postrender_beats.json", "w"), indent=1)
