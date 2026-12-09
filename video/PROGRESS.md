# Promo video: progress and how to resume

Updated 2026-12-08. Plan: `~/.claude/plans/ok-now-use-video-shotcraft-robust-flask-of-a905468b-76de-4581-b1a3-c27d1aa2eb2c.md`.
Mode: video-shotcraft autonomous free creation; music + SFX; ~45s, 16:9.

## Done

- **Part A, dashboard upgrades** (branch `dashboard`, PR #2), pushed, CI green:
  - source drawer
  - "How it was checked" panel
  - postmark
  - logo
  - `--demo` Sample run
  - stamp-padding fix
- **Stages 0–6:** brief, music analysis, styleframe, captures, all 11 shots, SFX, measured
  output offset, post-render beat check. See `DESIGN.md`.
- **Stage 7, independent review:** `REVIEW.md`. All four must-fix items are fixed:
  1. the check rows no longer break apart (PageCam is flat unless it tilts)
  2. title 3 now says "By default, every email / waits for *you*." (auto mode exists)
  3. the finale has one cut-out per feature, including the soft ask
  4. longer holds: the saved shot gained a beat, the route brakes earlier
- Most suggestions are applied as well; the rest are recorded as deliberate deviations in
  `DESIGN.md` §3.
- The audibility check (`analysis/sfx_audibility.py`) now measures each SFX against the music
  alone, and the masked sounds were raised.

## Left to do

- **Motion workbench:** port 5198 is taken by another project's workbench (fable-game). When it
  is free, run `node ~/.claude/skills/video-shotcraft/workbench/scripts/open.mjs video`, then
  `npm run parity`.
- **Optional:** delete the unused `public/audio/sfx/fs-257518.mp3` and its manifest and credits
  entries. It was left in place because deleting files needs the owner's OK.

## Running things

- **Renders:** `npm run render` and `npm run render:nobgm` → `out/promo.mp4`,
  `out/promo-nobgm.mp4` (`out/` is git-ignored).
- **Checks** (`SS` = any scratch folder):
  - extract audio:
    `ffmpeg -i out/promo.mp4 -ac 1 -ar 48000 $SS/with.wav`, and the same for the no-BGM render
  - beat check:
    `uv run --no-project --with librosa --with scipy --python 3.11 analysis/postrender_beats.py $SS/with.wav $SS/without.wav 0.042667`
  - SFX table as JSON: bundle `src/sfx.ts` with `node_modules/.bin/esbuild` and
    `JSON.stringify(SFX)`
  - audibility:
    `uv run --no-project --with librosa --python 3.11 analysis/sfx_audibility.py $SS/with.wav $SS/without.wav $SS/sfx.json`
  - The `--no-project` flag stops uv from writing `uv.lock` in the repo root.
- **Demo dashboard:**
  - `python -m src.main ui --demo --port 8765` from the repo root; it needs Postgres
    (`docker compose up -d`).
  - Before re-capturing, reset its database:
    `docker compose exec -T postgres dropdb -U research_agent --if-exists research_agent_demo`
- **Previews:**
  - stills: `npx remotion still src/index.ts OutreachPromo out/qa/<name>.png --frame=<n>`
  - studio: `npm run dev`
