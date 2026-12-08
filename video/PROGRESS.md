# Promo video: progress and how to resume

Saved 2026-12-08. Plan: `~/.claude/plans/ok-now-use-video-shotcraft-robust-flask-of-a905468b-76de-4581-b1a3-c27d1aa2eb2c.md`.
Mode: video-shotcraft autonomous free creation; music + SFX; ~45s, 16:9.

## Done

- **Part A, dashboard upgrades** (branch `dashboard`, PR #2), pushed:
  - source drawer
  - "How it was checked" panel
  - postmark
  - logo
  - `--demo` Sample run
  - stamp-padding fix
  - **CI for commits `e132788` and `b18dded` not yet checked.**
- **Stage 0–1:**
  - music analysis: House Vibez, 122 BPM, passes the grid checks; Cat Walk fails
  - `DESIGN.md` brief, tokens and map
  - styleframe
- **Stage 4:** `scripts/capture/capture.mjs` captures the demo dashboard at 2–5x into
  `public/textures/live/` and `src/live-layout.json`. Re-running it needs a reset demo DB (see
  below).
- **Stage 5:** all 11 shots in `src/shots/`, on the beat grid (`src/timeline.ts`, `src/beat.ts`).
- **Stage 6, partly done:**
  - 20 CC0 Freesound SFX in `public/audio/sfx/`, with manifest and credits; quiet ones were
    peak-normalized by `scripts/normalize-sfx.py`
  - the SFX table `src/sfx.ts` is derived from each shot's exported action frames
  - drafts: `out/promo-draft2.mp4` (with music) and `out/promo-draft2-nobgm.mp4` (`out/` is
    git-ignored)

## Next, in order

1. **Output offset.** Measure the output audio offset: cross-correlate the stamp, click and
   impact originals against the no-music render's audio, set `OUTPUT_AUDIO_OFFSET_F` in
   `src/sfx.ts`, and record the method in `DESIGN.md`.
2. **Beat check.** Post-render beat check (music-beat-sync §5b): re-fit the grid on the rendered
   audio and confirm every shot boundary is within 3f. Use
   `uv run --no-project --with librosa --with scipy --python 3.11 ...`; the `--no-project` flag
   stops uv from writing `uv.lock` in the repo root.
3. **Audibility.** Check every SFX is audible in the render and that nothing clips (the draft-2
   peak is −0.5 dB, so consider pulling the BGM or the impact down a little).
4. **Update `DESIGN.md`'s storyboard** to the final beats and copy:

   | Shot | Beats |
   |---|---|
   | open | 0–8 |
   | hero | 8–22 |
   | title1 | 22–26 |
   | add | 26–32 |
   | route | 32–41 |
   | title2 | 41–45 |
   | check | 45–53 |
   | soft | 53–66 |
   | title3 | 66–70 |
   | saved | 70–77 |
   | finale | 77–92 |

   - Soft ask copy: "Reply by Friday." → "Would you be open to a chat?" + "I would completely
     understand if not."
5. **Workbench.** Write `src/workbench.ts` (references/workbench.md §2–3), then run
   `node ~/.claude/skills/video-shotcraft/workbench/scripts/open.mjs video` and `npm run parity`.
6. **Independent review.** A clean-context subagent runs `references/final-review.md` with the
   inputs listed there; fix the must-fix items.
7. **Final renders:** `npm run render` and `npm run render:nobgm` → `out/promo.mp4`,
   `out/promo-nobgm.mp4`.
8. **Wrap up.** Commit and push `promo-video`, then open the workbench for the user.

## Running things

- **Demo dashboard:**
  - `python -m src.main ui --demo --port 8765` from the repo root; it needs Postgres
    (`docker compose up -d`).
  - Before re-capturing, reset its database:
    `docker compose exec -T postgres dropdb -U research_agent --if-exists research_agent_demo`
- **Previews:**
  - stills: `npx remotion still src/index.ts OutreachPromo out/qa/<name>.png --frame=<n>`
  - studio: `npm run dev`
