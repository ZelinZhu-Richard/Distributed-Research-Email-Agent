# Outreach desk promo: design spec

Mode: **autonomous free creation** (video-shotcraft `references/pipeline.md`). Chosen by the
user: music plus sound effects, about 45s, 16:9. This file records every decision the final
review checks against.

## 0. Product brief

**Product.** Outreach desk is an agent you run on your own machine. It:
- finds professors and founders on pages you point it at, or ones you add yourself
- reads each person's page and judges whether they fit one of your goals
- writes a short, humble email in which **every claim quotes a source**
- fact-checks each email in code and with a second reader
- puts each email in your Gmail drafts for you to read before it goes

**Audience.** Visitors at a project display (students, faculty, judges), watching on a screen
in a noisy room. The film has to read **with the sound off**: captions on every feature shot.

**Core selling points, in priority order**:

| # | Must-show feature | Why it matters |
|---|---|---|
| 1 | Every claim is highlighted beside the source quote that backs it | Trust: the email says nothing it can't prove |
| 2 | The fact-check holds back a draft with an unsourced number | Safety: it stops instead of guessing |
| 3 | Emails ask softly and make it easy to say no | Respect for the reader's time |
| 4 | The route of stages, for many people at once | Scale without losing care |
| 5 | Add a person (or scan a page) and run | How you use it |
| 6 | Checked, then saved to your Gmail drafts | You stay in control |

### Requirement → execution decision table

| Requirement | Decision in this film |
|---|---|
| Show the real product | Real 2× screenshots of `python -m src.main ui --demo` (Q1), filmed with PageCam |
| Sound off | ≥56px captions on every feature shot; title cards carry the story between them |
| Humble tone (user feedback) | Copy never boasts; the soft-ask shot shows a demanding ask being replaced by a gentle one |
| Data | Only the made-up `--demo` sample: fictional people, `.example` domains, the "Jordan Example" profile. No real names or addresses (D1, D2, D5) |
| Format | 1920×1080 @ 30fps, 92 beats = 1359 frames (45.3s) |
| Audio | Mixkit "House Vibez" (Lily J), Mixkit Stock Music Free License, no attribution required. SFX from Freesound, CC0 by default. Two renders from one timeline: `promo.mp4` and `promo-nobgm.mp4` |
| Call to action | Wordmark, tagline and the GitHub repository path |

## 1. Music (music-beat-sync §1–3)

- **Candidates**, analysed in `analysis/<track>/`:
  - **House Vibez:** 122.000 BPM. Grid match 98.1%, mean 6.8ms, drift 1.4ms, beat 0 on a
    real attack. **Passes.**
  - **Cat Walk:** best grid match 94.9%. **Fails** the 98% bar.
- **Chosen:** House Vibez.
- **Tie-break:** the half-tempo grid (61 BPM) matched as often as 122. Kick coverage
  (0.32 against 0.15) settled it in favour of the 1× grid.
- **Grid:**
  - `t0 = 7.92879s`, `T = 0.491802s`
  - Music starts at track time 21.7000s (`trimBefore` 651 frames, on a bar line)
  - `SOURCE_BEAT0 = -0.00075s`
  - `beatF(n) = round((SOURCE_BEAT0 + n·T)·30)`
- **Structure in film beats:**

| Film beats | Music | Use |
|---|---|---|
| 0–59 | Steady melodic section, no strong kick (RMS 0.28–0.33) | Open, hero and features at an even, calm pace |
| 60–79 | Breakdown, energy falling to RMS 0.22 | The soft-ask typing and the third title card: the quietest moments |
| 77–83 | Kicks build from 80 | The finale's group photo assembles, one element landing per beat (78–83) |
| **84** | **Drop** (RMS 0.37) | **Wordmark impact**: the film's one whole-frame hit |
| 88 | Strongest kick in the window | Tagline and call to action land (element layer only) |
| 92 | — | End (frame 1359): music fades over the last 36 frames, picture fades to ink over the last 12 |

- **Accent kicks** at beats 21 and 41 fall right on cuts (title cards 1 and 2).
- **Whole-frame impacts (R4):** 1, at beat 84. Everything else stays on the element layer.

## 2. Visual direction: "Ink on a cool desk"

The film's look comes from the product's own tokens (`src/web/static/app.css`). It doesn't use
a promo skin.

| Token | Value | Use |
|---|---|---|
| desk | `#e9edf3` + Canvas UI linen | Every background |
| paper | white + Canvas UI paper grain | Letters, title cards |
| ink | `#1a2147` | Type, rules, cursor, accents |
| soft ink | `#535b7c` | Secondary text |
| rule | `#cbd2df` | Hairlines |
| highlighter | `#ffec8c` / lit `#ffdb4d` | **Only** claims and their evidence |
| red pencil | `#b4232a` | **Only** problems (held back, ✗) |
| stamp green | `#1d6a50` | **Only** sent / passed |
| type | Charter (titles, letters, numbers) + Avenir Next (UI, captions) | No other families |

**Motion personality:** between "pro/trust" and "calm".
- Entrances and pushes take ~24f on `bezier(0,0,0.2,1)` with no overshoot.
- Landings that settle use `bezier(0.34,1.4,0.44,1)` (y1 > 1) only where something physically
  lands: the postmark, the finale group photo.
- The signature motion is the **highlighter stroke** drawing across a claim, used as a hero
  once (shot 2).

**Banned (V3/V4):**
- neon, glow on white, cyber or HUD looks
- Ink Press cream/amber; amber or marker yellow anywhere outside claims
- handheld shake (Q3)
- mass glints (Q4)

**Styleframe** (`styleframe/index.html`, shot by `styleframe/shoot.mjs`): three frames in
`styleframe/frame-{title,letter,outro}.jpg`. Checked:
- Charter at 112px reads as editorial on the product's paper grain.
- A 2× capture stays sharp at film scale.
- The caption (Avenir Next 600, 58px, on a white card) passes Q11.
- The outro holds size order: wordmark 150px, then tagline 56px, then repo 40px.

Change for production: the outro uses real cut-outs from the dashboard, not hand-made chips
(Q1). The chip with middle-dot separators in the styleframe was a stand-in only.

**Textures:** `public/textures/{paper,linen}.jpg` are rendered from the product's own Canvas UI
bundle by `scripts/textures/textures.mjs`, so title cards share the dashboard's materials.

## 3. Feature → shot map

`SC` is the skill folder, `~/.claude/skills/video-shotcraft`. Each card's file and its exact
demo TSX are read in full before that shot is built; known-pitfall parameters are never
loosened.

| Feature | Card · style | Demo (exact source) | Page state |
|---|---|---|---|
| Brand | brand-ink-open | `SC/demos/typography/brand-ink-open/BrandInkOpen.tsx` | Logo + wordmark (brand segment, not a replica) |
| 1 Claims ↔ sources (hero) | cursor-flyover | `SC/demos/camera/cursor-flyover/CursorFlyover.tsx` | Maya's letter: overview, claims hovered, source drawer open |
| 5 Add a person | type-and-filter | `SC/demos/interaction/type-and-filter/TypeAndFilter.tsx` | Add dialog: empty backplate + filled |
| 4 Route during a run | timeline-travel | `SC/demos/data/timeline-travel/TimelineTravel.tsx` (adapted onto PageCam) | Overview mid-sample-run |
| 2 Fact-check | draw-svg-trace (trace + underline) | `SC/demos/ui-entrance/draw-svg-trace/DrawSvgTrace.tsx` | Helen's held-back letter |
| 3 Asks softly | typewriter-moves · error-retype | `SC/demos/typography/typewriter-moves/TypewriterErrorRetype.tsx` | Typography on paper |
| 6 Checked, saved | row-embed | `SC/demos/ui-entrance/row-embed/RowEmbed.tsx` | Tomás's checks panel |
| Breathers | paper-title-card | `SC/demos/typography/paper-title-card/PaperTitleCard.tsx` | Text only |
| Finale | outro-group-photo-launch | `SC/demos/outro/outro-group-photo-launch/OutroGroupPhotoLaunch.tsx` | One element per feature |

## 4. Storyboard (final; frame bounds = `beatF`, which includes the measured output offset)

Picture locked 2026-12-08. Two changes from the first draft, both to keep a card's hard limit:
- **add** takes a beat from **route**, so the 13-character name can type at 3f per character.
- **soft** takes a beat from the **finale**, so error-retype keeps its three speeds and a still
  ending of 50f or more.

| # | Beats | Frames | Shot | Main action | Caption / title |
|---|---|---|---|---|---|
| 1 | 0–8 | 0–119 | Brand open | The pen draws the logo (envelope, flap, highlighter stroke); "Outreach desk" presses in letter by letter; kicker types; 33f hold; lifts away in 7f | — |
| 2 | 8–22 | 119–326 | Hero: letter + sources | Overview → fly to Maya's letter; highlighter strokes draw the four claims, notes fade in; cursor to claim 2 (note 2 lights); cursor to note 4, click → source drawer slides in with the quote lit; 35f hold | "Every claim quotes its source." |
| 3 | 22–26 | 326–385 | Title 1 | Words press in; underline closes | "It reads their *work* / before it writes." |
| 4 | 26–32 | 385–473 | Add a person | "Iris Nakamura" typed into the real Name field at 3f/char (focus ring, caret); pull back; cursor clicks "Add person" (double ripple); Iris lands in the list | "Add someone, or scan a whole faculty page." |
| 5 | 32–41 | 473–606 | Route during a run | Whole page with the "Sample run: Writing to Ana Sousa" pill; dive to the route; travel with counts rolling in; hard stop on "In Gmail drafts", push ×1.28; 31f hold | "It reads each page, judges the fit, and writes." |
| 6 | 41–45 | 606–665 | Title 2 | — | "No source? / The draft *waits* for you." |
| 7 | 45–53 | 665–783 | Fact-check | Corner marks; red pencil traces the held-back box along its own radii; close; contents ink in; wavy underline under "2019"; 36f hold | "An unsourced number holds the draft back." |
| 8 | 53–66 | 783–975 | Asks softly | "Reply by Friday." (2f/char) → hesitate → delete (1.5f) → "Would you be open to a chat?" (1.5f) → "I would completely understand if not."; 52f still | — (the words are the message) |
| 9 | 66–70 | 975–1034 | Title 3 | — | "You read *every* email / before it goes." |
| 10 | 70–77 | 1034–1137 | Checked, then saved | Eight check rows drop into their real slots (green seams); 15f rest; camera rises; DRAFT postmark lands; 30f hold | "Checked twice, then saved to your drafts." |
| 11 | 77–92 | 1137–1359 | Finale | Seven cut-outs land one per beat (78–83); logo presses in on the drop (84, the one whole-frame hit); letters, rule, tagline on the strongest kick (88); repo; hold; fade to ink | — |

QA stills for each shot are archived in `out/qa/` (mid-action and settled).

## 4b. Sound (stage 6)

- **Music:** House Vibez, volume 0.42, 18f fade in, 36f fade out. The `bgm` prop turns it off
  for `promo-nobgm.mp4`; everything else comes from the same timeline.
- **SFX:**
  - 111 entries in `src/sfx.ts`, derived from the shots' exported action frames.
  - 20 Freesound CC0 sounds; files, licenses and edits are recorded in
    `public/audio/sfx/audio-manifest.json` and `FREESOUND-CREDITS.md`.
  - The quiet files were peak-normalized to −3 dBFS (`scripts/normalize-sfx.py`).
  - Sounds were chosen by source (real marker, pencil, keys, mouse, stamp, paper). They were not
    auditioned by ear: measurements are not listening.
- **Output offset** (sound-design §4.6), measured 2026-12-08:
  - Pipeline: Remotion 4.0.484, H.264 + AAC in MP4, 48 kHz.
  - Method: normalized cross-correlation of sharp originals against the no-music render
    (`analysis/output_offset.py`).
  - Result: the route thump (NCC 1.00) and the drop impact (NCC 0.90) both measure +1.28f,
    i.e. 2048 samples of AAC priming.
  - The clicks and the stamp were too masked by overlapping sounds to correlate (NCC < 0.2), so
    they were not used.
  - The music agrees: its heard beat 0 sits at +36 ms.
  - Compensation is in one place each: `OUTPUT_AUDIO_OFFSET_SEC` in `src/beat.ts` (for cuts) and
    `OUTPUT_AUDIO_OFFSET_F` in `src/sfx.ts` (for SFX). `SOURCE_BEAT0` is untouched.
  - After compensation, the probes are heard exactly on their target frame (residual 0f).
- **Post-render beat check** (music-beat-sync §5b, `analysis/postrender_beats.py`):
  - The two renders' difference is the music as heard.
  - Fitted with the known BPM: match 97.8%, mean 4.9 ms.
  - All 13 beat-anchored cuts are within 0.6f.
  - Beat 0 is 1.07f by design: the film starts at frame 0 and the first beat is heard 1.07f
    later.
  - Mean error +0.09f, so there is no systematic offset. Table in
    `analysis/postrender_beats.json`.
- **Audibility** (`analysis/sfx_audibility.py`): all 111 entries reach within 6 dB of their
  expected peak in the render. The mix peaks below 0 dBFS.

## 5. Data and safety

- The only data is the `--demo` sample. The database is reset before capture, and no real
  people, emails or keys appear.
- The repository URL is public and belongs to the user.
