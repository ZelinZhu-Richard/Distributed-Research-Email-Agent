"""Check every SFX stands out from the music (final-review A6).

A peak test on the with-music render proves nothing (the peak there is the music), so this
measures each sound against the music alone, in the sound's own frequency bands:

- sfx   = the no-music render (SFX only)
- music = with-music render − no-music render (both come from one timeline, so they line up
  sample for sample; what is left is the music plus a little coding noise)

For each entry, search the window where its peak should land for the SFX's loudest moment
(three STFT columns, ~16 ms: a click is judged by its attack, not diluted over a long window),
find the bins that carry 80% of the SFX energy there, and compare SFX and music energy in those
bins at that moment. Rise ≥ 6 dB: clear. 3–6 dB: weak. < 3 dB: masked.

Run: uv run --no-project --with librosa --python 3.11 analysis/sfx_audibility.py \
       WITH.wav WITHOUT.wav SFX.json [OUTPUT_OFFSET_SEC]
SFX.json is the SFX table from src/sfx.ts (bundle it with esbuild and JSON.stringify it).
"""

import json
import sys

import librosa
import numpy as np

SR = 48000
FPS = 30
N_FFT = 1024
HOP = 256

with_bgm, _ = librosa.load(sys.argv[1], sr=SR, mono=True)
sfx_only, _ = librosa.load(sys.argv[2], sr=SR, mono=True)
table = json.load(open(sys.argv[3]))
offset = float(sys.argv[4]) if len(sys.argv) > 4 else 2048 / 48000
manifest = {a["file"]: a for a in json.load(open("public/audio/sfx/audio-manifest.json"))["assets"]}

n = min(len(with_bgm), len(sfx_only))
music = with_bgm[:n] - sfx_only[:n]
sfx_only = sfx_only[:n]
print(f"with-music peak {20 * np.log10(np.abs(with_bgm).max()):.1f} dBFS, "
      f"SFX-only peak {20 * np.log10(np.abs(sfx_only).max()):.1f} dBFS")

S = np.abs(librosa.stft(sfx_only, n_fft=N_FFT, hop_length=HOP)) ** 2
M = np.abs(librosa.stft(music, n_fft=N_FFT, hop_length=HOP)) ** 2


def col(t: float) -> int:
    return int(round(t * SR / HOP))


rows = []
for s in table:
    a = manifest[s["src"].split("/")[-1]]
    peak_t = s["from"] / FPS + a["analysis"]["energy_peak_seconds"] + offset
    dur = min((s.get("durationInFrames") or 90) / FPS, a["analysis"]["duration_seconds"])
    # The loudest moment is searched in the 150 ms around the expected peak (300 ms for long
    # textures such as the riser and the pencil trace).
    lo, hi = (peak_t - 0.03, peak_t + 0.12) if dur < 0.6 else (peak_t - 0.15, peak_t + 0.15)
    c0, c1 = max(0, col(lo)), min(S.shape[1], col(hi) + 1)
    pk = c0 + int(np.argmax(S[:, c0:c1].sum(axis=0)))
    cols = slice(max(0, pk - 1), pk + 2)
    s_pow = S[:, cols].mean(axis=1)
    m_pow = M[:, cols].mean(axis=1)
    order = np.argsort(s_pow)[::-1]
    keep = order[: np.searchsorted(np.cumsum(s_pow[order]), 0.8 * s_pow.sum()) + 1]
    rise = 10 * np.log10(s_pow[keep].sum() / (m_pow[keep].sum() + 1e-12))
    verdict = "clear" if rise >= 6 else "weak" if rise >= 3 else "MASKED"
    rows.append((s["from"], s["label"], rise, verdict))

for f, label, rise, verdict in sorted(rows, key=lambda r: r[2]):
    if verdict != "clear":
        print(f"f{f:<5} {label:<52} {rise:+5.1f} dB  {verdict}")
counts = {v: sum(r[3] == v for r in rows) for v in ("clear", "weak", "MASKED")}
lowest = sorted(rows, key=lambda r: r[2])[:5]
print("lowest five:", ", ".join(f"{r[1]} {r[2]:+.1f} dB" for r in lowest))
print(f"{len(rows)} entries: {counts['clear']} clear (≥6 dB), {counts['weak']} weak (3–6 dB), "
      f"{counts['MASKED']} masked (<3 dB)")
