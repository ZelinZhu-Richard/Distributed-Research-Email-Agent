"""Raise quiet Freesound SFX to a -3 dBFS sample peak (sound-design: quiet assets are
pre-normalized), then re-measure each file and record the edit in the manifest and credits.

Run: python3 scripts/normalize-sfx.py
"""

import hashlib
import json
import subprocess
import tempfile
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "public" / "audio" / "sfx"
SFX = Path.home() / ".claude/skills/video-shotcraft/assets/scripts/sfx-source.py"
TARGET_PEAK = -3.0
QUIET_BELOW = -9.0  # was -12; lowered after the audibility check found the -9.8 dBFS click masked

manifest_path = ROOT / "audio-manifest.json"
manifest = json.loads(manifest_path.read_text())
credits_path = ROOT / "FREESOUND-CREDITS.md"
credits = credits_path.read_text()

for asset in manifest["assets"]:
    peak = asset["analysis"]["sample_peak_dbfs"]
    if peak >= QUIET_BELOW or any(c.get("action") == "peak-normalize" for c in asset["changes"]):
        continue
    gain = round(TARGET_PEAK - peak, 2)
    path = ROOT / asset["file"]
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / asset["file"]
        subprocess.run(
            ["ffmpeg", "-loglevel", "error", "-y", "-i", str(path), "-af", f"volume={gain}dB",
             "-c:a", "libmp3lame", "-q:a", "2", str(out)],
            check=True,
        )
        out.replace(path)
    report = Path(tempfile.mkstemp(suffix=".json")[1])
    subprocess.run(["python3", str(SFX), "analyze", str(path), "--output", str(report)], check=True, capture_output=True)
    analysis = json.loads(report.read_text())
    analysis = analysis.get("analysis", analysis)
    if isinstance(analysis, list):
        analysis = analysis[0].get("analysis", analysis[0])
    asset["analysis"] = analysis
    asset["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    note = f"Peak-normalized: +{gain} dB to {TARGET_PEAK} dBFS sample peak, re-encoded MP3 (libmp3lame q2)"
    asset["changes"].append({"action": "peak-normalize", "gain_db": gain, "at": datetime.now(UTC).isoformat(), "note": note})
    marker = f"{asset['file']} — "
    block_start = credits.index(marker)
    edit_at = credits.index("Edits:", block_start)
    line_end = credits.index("\n", edit_at)
    credits = credits[:edit_at] + f"Edits: {note}." + credits[line_end:]
    print(f"{asset['file']}: {peak:.1f} dBFS -> {analysis.get('sample_peak_dbfs')} dBFS (+{gain} dB)")

manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
credits_path.write_text(credits)
