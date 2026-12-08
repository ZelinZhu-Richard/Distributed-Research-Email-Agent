"""Beat grid, hit classes and energy structure for the promo's music (music-beat-sync §1-3).

Run: uv run --with librosa --with scipy --python 3.11 analysis/beat_analysis.py <track.mp3> <name>
Writes analysis/<name>/beat_data.json and grid_drift.json. All times are float seconds.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import librosa
import numpy as np
from scipy.signal import butter, sosfilt

MATCH_TOLERANCE_S = 0.050  # a grid beat "hits" if a real attack is within ±50 ms
FILM_S = 45.0


def band_env(y: np.ndarray, sr: int, lo: float, hi: float) -> tuple[np.ndarray, np.ndarray]:
    sos = butter(4, [lo, hi], btype="band", fs=sr, output="sos")
    env = librosa.onset.onset_strength(y=sosfilt(sos, y), sr=sr)
    return env, librosa.times_like(env, sr=sr)


def fit_grid(beats: np.ndarray) -> tuple[float, float, np.ndarray]:
    i = np.arange(len(beats))
    a = np.vstack([i, np.ones_like(i)]).T
    (period, t0), *_ = np.linalg.lstsq(a, beats, rcond=None)
    return float(t0), float(period), beats - (t0 + i * period)


def score(grid: np.ndarray, onsets: np.ndarray) -> dict[str, float]:
    nearest = np.array([onsets[np.argmin(np.abs(onsets - t))] - t for t in grid])
    hit = np.abs(nearest) <= MATCH_TOLERANCE_S
    slope = float(np.polyfit(grid[hit], nearest[hit], 1)[0]) if hit.sum() > 2 else 0.0
    return {
        "match": float(hit.mean()),
        "mean_abs_ms": float(np.abs(nearest[hit]).mean() * 1000) if hit.any() else 1e9,
        "drift_ms_total": abs(slope) * float(grid[-1] - grid[0]) * 1000,
        "first_beat_ok": bool(hit[0]),
    }


def main(path: str, name: str) -> None:
    out = Path(__file__).parent / name
    out.mkdir(parents=True, exist_ok=True)
    y, sr = librosa.load(path, sr=None, mono=True)
    duration = len(y) / sr
    perc = librosa.effects.hpss(y)[1]

    _, beats = librosa.beat.beat_track(y=perc, sr=sr, tightness=400, units="time")
    t0, period, residual = fit_grid(np.asarray(beats))
    onsets = librosa.onset.onset_detect(y=perc, sr=sr, units="time", backtrack=False)

    # Strong kicks, to break half/double-tempo ties: the right grid covers them (§1).
    kick_env, kick_t = band_env(perc, sr, 40, 160)
    peaks = librosa.util.peak_pick(kick_env, pre_max=3, post_max=3, pre_avg=10, post_avg=10,
                                   delta=float(np.percentile(kick_env, 90)) * 0.3, wait=5)  # fmt: skip
    kicks = kick_t[peaks]
    kicks = kicks[kick_env[peaks] >= np.percentile(kick_env[peaks], 50)]

    candidates = {}
    for factor in (0.5, 1.0, 2.0):
        p = period / factor
        n = int((duration - t0) / p)
        grid = t0 + np.arange(n) * p
        cover = float(np.mean([np.min(np.abs(grid - k)) <= MATCH_TOLERANCE_S for k in kicks]))
        candidates[f"{factor}x"] = {"bpm": 60.0 / p, "T": p, "kick_coverage": cover,
                                    **score(grid, onsets)}  # fmt: skip

    def rank(c: dict[str, float]) -> tuple[bool, float, float]:
        return (c["match"] >= 0.98, round(c["kick_coverage"], 2), -c["mean_abs_ms"])

    winner = max(candidates, key=lambda k: rank(candidates[k]))
    best = candidates[winner]
    period = best["T"]
    # Refine t0 and T on the onsets nearest each grid beat, for the reported residual.
    n_all = np.arange(int((duration - t0) / period))
    grid = t0 + n_all * period
    nearest = np.array([onsets[np.argmin(np.abs(onsets - t))] for t in grid])
    keep = np.abs(nearest - grid) <= MATCH_TOLERANCE_S
    a = np.vstack([n_all[keep], np.ones(keep.sum())]).T
    (period, t0), *_ = np.linalg.lstsq(a, nearest[keep], rcond=None)
    period, t0 = float(period), float(t0)
    residual = nearest[keep] - (t0 + n_all[keep] * period)

    hits = []
    bands = {"kick": (40, 160), "snare_body": (150, 500), "snare_crack": (1000, 3000),
             "hihat": (6000, 14000)}  # fmt: skip
    envs = {k: band_env(perc, sr, lo, hi) for k, (lo, hi) in bands.items()}
    beat_count = int((duration - t0) / period)
    per_beat = []
    for n in range(beat_count):
        t = t0 + n * period
        row = {"n": n, "t": t}
        for k, (env, times) in envs.items():
            row[k] = float(env[np.argmin(np.abs(times - t))])
        per_beat.append(row)
    for k in ("kick", "snare_body", "hihat"):
        values = np.array([r[k] for r in per_beat])
        threshold = np.percentile(values, 75)
        for r in per_beat:
            if r[k] >= threshold:
                hits.append({"t": r["t"], "s": r[k], "k": k.replace("_body", "")})

    rms = librosa.feature.rms(y=y)[0]
    rms_t = librosa.times_like(rms, sr=sr)
    per_beat_rms = [float(rms[np.argmin(np.abs(rms_t - (t0 + n * period)))]) for n in range(beat_count)]
    bars = []
    for b in range(0, beat_count - 3, 4):
        bars.append({"bar": b // 4, "beat": b, "t": t0 + b * period,
                     "rms": float(np.mean(per_beat_rms[b:b + 4])),
                     "kick": float(np.mean([per_beat[i]["kick"] for i in range(b, b + 4)])),
                     "hihat": float(np.mean([per_beat[i]["hihat"] for i in range(b, b + 4)]))})  # fmt: skip

    # Candidate 45 s windows starting on a bar line: prefer a quiet start that builds to a strong end.
    film_beats = int(round(FILM_S / period))
    windows = []
    for bar in bars:
        start_beat = bar["beat"]
        if start_beat + film_beats >= beat_count:
            break
        seg = np.array(per_beat_rms[start_beat:start_beat + film_beats])
        q = len(seg) // 4
        windows.append({"start_beat": start_beat, "start_s": bar["t"],
                        "first_quarter_rms": float(seg[:q].mean()),
                        "last_quarter_rms": float(seg[-q:].mean()),
                        "build": float(seg[-q:].mean() - seg[:q].mean())})  # fmt: skip
    windows.sort(key=lambda w: -w["build"])

    data = {"track": Path(path).name, "sr": sr, "duration_s": duration, "bpm": 60.0 / period,
            "t0": t0, "T": period, "fit_residual_max_ms": float(np.abs(residual).max() * 1000),
            "grid": winner, "beats": [t0 + n * period for n in range(beat_count)],
            "hits": hits, "bars": bars, "rms_per_beat": per_beat_rms,
            "kick_per_beat": [r["kick"] for r in per_beat],
            "windows_by_build": windows[:6]}  # fmt: skip
    (out / "beat_data.json").write_text(json.dumps(data, indent=1))
    (out / "grid_drift.json").write_text(json.dumps({
        "tolerance_ms": MATCH_TOLERANCE_S * 1000, "candidates": candidates, "winner": winner,
        "reason": "passes match >= 98%, then best kick coverage, then lowest mean_abs_ms "
                  "(music-beat-sync §1, §3)"}, indent=1))  # fmt: skip

    print(f"{name}: {duration:.1f}s  BPM={60 / period:.3f}  t0={t0:.4f}  T={period:.5f}  "
          f"fit residual max={np.abs(residual).max() * 1000:.1f}ms  grid={winner}")  # fmt: skip
    for k, c in candidates.items():
        print(f"  {k:>4}: bpm={c['bpm']:.2f} match={c['match']:.3f} "
              f"mean={c['mean_abs_ms']:.1f}ms drift={c['drift_ms_total']:.1f}ms "
              f"kicks={c['kick_coverage']:.2f} "
              f"first={c['first_beat_ok']}")  # fmt: skip
    print("  bars (bar: rms kick hihat):")
    print("   " + "  ".join(f"{b['bar']}:{b['rms']:.3f}/{b['kick']:.1f}" for b in bars[:40]))
    for w in windows[:4]:
        print(f"  window from beat {w['start_beat']} ({w['start_s']:.1f}s): "
              f"start rms {w['first_quarter_rms']:.3f} -> end {w['last_quarter_rms']:.3f}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
