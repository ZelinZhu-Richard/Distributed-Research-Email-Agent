# Final review: promo-rc1

Independent review against `video-shotcraft/references/final-review.md` and `aesthetic-rules.md`.
Mode: autonomous free creation (DESIGN.md). Inputs: `out/promo-rc1.mp4`, `out/promo-rc1-nobgm.mp4`
(1920×1080, 30 fps, 1359 frames), `out/review/frames/`, frames I extracted myself, DESIGN.md §0–5,
styleframes, the nine cards, their demo TSX, their `library.json` records, the gallery sheets, `src/`,
the audio manifest and credits, and re-runs of the `analysis/` scripts. Frame numbers are absolute (fN).
Audio measurements come from `ffmpeg`-extracted WAVs of both renders, plus three checks I added myself:
the per-entry lag of every SFX in the no-BGM render, a per-band masking check (music = with − without),
and a frame-difference scan of the whole film.

## Checklist

### P: product goal
P1 ✓ Positioning and audience are clear: the kicker "Humble, fact-checked research outreach" (f100), student-to-professor letters (f245, f715), and the tagline plus repo (f1330). The brief's "runs on your own machine" is never said, but it is not a must-show feature.
P2 ✓ Screen time follows the priority table. Claims ↔ sources is the longest feature shot (f119–326, 207f). Then come the soft ask (f783–975), the route (f473–606), the fact-check (f665–783), saved (f1034–1137) and add (f385–473).
P3 ✗ f1025 "You read every email before it goes." conflicts with README.md:4 and :88 ("Or sends it, in auto mode"; `run --mode auto` sends without review). The DESIGN §0 brief leaves auto mode out, so the brief and the README disagree. The other claims check out: scan (README:55, "Scan a page" button at f480), the second reader (src/checks.py:138, f1090) and the held-back draft (f715).
P4 ✓ Every row of the decision table shows up in the film:
- real captures (`scripts/capture/capture.mjs`)
- 58px captions on all five feature shots (f245, f410, f540, f715, f1090)
- the humble rewrite (f815 → f960)
- demo data only
- 1920×1080 @ 30, 1359f
- House Vibez plus Freesound CC0 SFX
- two renders
- wordmark, tagline and repo (f1330)

### F: feature completeness
F1 ✓ All six must-show features have a readable shot: 1 at f245/f300, 2 at f715/f770, 3 at f815–960, 4 at f480/f600, 5 at f410/f450/f468, 6 at f1090/f1130.
F2 ✗ The "every claim / source" line repeats. It appears as the hero caption "Every claim quotes its source." (f245) and as the check row "Every claim quotes a source" (f1090). In the final frame the same cut-out sits beside the tagline "…with a source for every claim." (f1330). The kicker "Humble…" (f100) and the tagline "Humbly…" also echo each other.
F3 ✗ The route shot (feature 4, "for many people at once") reads weakly. The counts roll in during a blurred sprint (f520–560 unreadable). At the stop only three small counts can be read (1 / 2 / 1, f600), and the caption describes stages, not scale. The other shots' page states read well: note 2 lights (f245), the drawer quote is lit (f300), 2019 is underlined (f770), the rows land (f1090) and the DRAFT postmark lands (f1130).

### V: visual direction
V1 ✓ Only Charter (titles, letters) and Avenir Next (captions, UI) are used, with ink #1a2147 type and the product's own paper and linen. It matches frame-title and frame-outro (compare f375 and f1330).
V2 ✓ Pacing is calm. Overshoot appears only on physical landings (postmark `M.land`, finale `FLY_EASE`); title and caption entrances have none (TitleCard.tsx, Caption.tsx). The route sprint is the one energetic camera move.
V3 ✓ There is no drift to Ink Press cream or amber, and no neon. The paper is cool white (f340, f815), the accent word is italic ink (f375), and the finale light is cool white (f1270).
V4 ✓ The banned items are absent:
- no handheld shake (holds measure 0.00 frame difference, e.g. f919–974)
- yellow only on claims, evidence and the product's own logo mark
- red only on problems (f715, "Needs you" at f1200)
- green only on passed or sent (f1090; SENT at f1330)

The opening's per-letter under-dashes are 2px ink, not light glints (f60).

### S: shot cards and gallery variants
S1 ✓ Every mapped card appears in its shot:
- brand-ink-open: f0–117
- cursor-flyover: f230–300 (cursor, click at f269, ripple, drawer)
- paper-title-card: f326, f606, f975
- type-and-filter: f391–460
- timeline-travel: f486–600
- draw-svg-trace: f673–747
- error-retype: f789–922
- row-embed: f1040–1082
- outro-group-photo-launch: f1137–1359
S2 ✓ typewriter-moves · error-retype: the library style-key `error-retype`, the demo `TypewriterErrorRetype.tsx` and the gallery `error-retype.mp4` are the same variant, and the film uses it (f815 → f850 → f960). The other eight cards have one style each, and every DESIGN §3 demo path exists.
S3 ✗ The motion grammar is mostly faithful:
- cursor-flyover: 16f cursor arc, click at leg + 22, 18f ripple
- type-and-filter: 3f per character
- timeline-travel: remap [0, .15, .88, 1] → [0, .055, .9, 1] and a 1 → 1.28 push in 10f
- draw-svg-trace: 36f trace with the closing flash
- error-retype: 2 / 1.5 / 1.5f per character
- row-embed: accelerating cues and 12f flights
- outro: bezier(0.34, 1.4, 0.44, 1) and a 4° crane

Deviations:
- (a) The row-embed flyers sit inside PageCam's `preserve-3d` container (`src/lib/PageCam.tsx`). The demo's `PageCam2D` uses a flat container when there is no 3D key. As a result the rotateX'd top half of each flying row goes behind the page plane and is cut off (f1044, f1048, f1056, f1060).
- (b) timeline-travel needs ≥30f still after the hard stop. Digits keep rolling at the right edge until f588, so only f589–605 (17f) is still.
- (c) The row-embed camera drift is cy +16 page px and zoom 1.58 → 1.64. The card has cy 500 → 740 and zoom 1.12 → 1.25.
- (d) The draw-svg-trace hold is 36f (f747–783); the card asks for 40f.
S4 ✗ Card pitfalls are broken:
- outro "every feature shown needs a representative": there is no element for feature 3, asks softly (f1330)
- row-embed "the page fills the frame at both ends": about 310px below the page bottom shows desk, with a weave seam at y≈760 (f1090)
- timeline-travel "≥30f still after the stop": see S3 (b)

The typewriter rule "use monospace or per-character spans" is also not followed (one proportional span in SoftAsk.tsx). However, I measured no reflow: the leftmost changed column advances steadily from f791 to f903.
S5 ✗ The screenshot adaptation shows seams:
- The camera leaves the page, so desk/page weave seams show: a vertical seam at x≈365 (f468), about 170px of off-page desk at the top (f600), and the bottom of f1090.
- The plain plate drops the footnote markers and leaves gaps such as "University  . Your" and "time   caught" (f160).
- The 95%-opaque caption card slices a highlighted line and lets body text ghost through (f715, f245, f410).
- The blurred finale backplate leaves a dark smudge at the top-right edge (f1200–1330, x≈1600–1700, y≈0–30).

Otherwise the targets land on real controls (the click at f269 hits note 4, the one at f451 hits "Add person").
S6 ✓ None of the nine library records is marked reference-only or missing a preview, and each has an mp4 (`gallery/api/library.json`).

### B: storyboard consistency
B1 ✓ Shot order, bounds and captions match §4 exactly. Exported SHOTS bounds: 0 / 119 / 326 / 385 / 473 / 606 / 665 / 783 / 975 / 1034 / 1137 / 1359. Caption windows run from hero f167–319 to saved f1040–1133.
B2 ✗ The film departs from the storyboard in six places:

| Storyboard says | Film does |
|---|---|
| "15f rest" before the camera rises | 7f still (f1083–1089) |
| "DRAFT postmark lands; 30f hold" | settles f1114, cut at f1137: 23f, with the caption fading over f1126–1133 |
| "push ×1.28; 31f hold" | 17f still (f589–605) |
| "One element per feature" (§3) | feature 3 is missing and the route is used twice (route + pill) |
| "Seven cut-outs land one per beat (78–83)" | the pill lands off the beat at f1159 |
| "Iris lands in the list" | a 4f cross-dissolve during a camera move (f455–459) |

SFX timing against action frames agrees (see A2).
B3 ✗ The wordmark holds pass: the opening holds f78–110 (33f), and the finale wordmark settles at ≈f1267 and holds until the fade at f1347. The batch ending fails: the last check row and its seam finish at f1082 and the camera moves at f1090, so the board is still for 7f (0.23 s), under 0.5 s.
B4 ✓ Only the two documented post-draft changes were made (add takes a beat from route, soft takes a beat from the finale). No shot was added or removed without a reason.

### D: data and asset safety
D1 ✓ Only the `--demo` sample is used (`src/web/demo.py`: fictional people, *.example.edu / *.example.com). The "Sample data" chip is visible (f468, f480).
D2 ✓ No keys, real people or internal addresses appear, and there is no localhost or browser chrome. The repo URL is public (`gh`: PUBLIC) and matches the git remote.
D3 ✓ Product pages are real 2–3× captures (`public/textures/live/*`). The only hand-made elements are non-replica typography (title cards, soft ask).
D4 ✓ Fonts, the drawer, stamps and digits all load (f300, f600, f1130). The empty counts at f480 are an intentional plate for the roll-in.
D5 ✓ The demo data is fictional and frozen (a scripted Sample run, README:65–66), with .example domains throughout.

### A: audio and rhythm
A1 ✓ House Vibez (house, 122 BPM) plays at 0.42 with 18f / 36f fades (Main.tsx). The mix averages −19.4 dB against −30.2 dB for SFX alone, and in the band check most SFX rise 10–35 dB above the music in their own bands.
A2 ✓ Re-measured in the no-BGM render, every isolated SFX sits within ±16 samples of its table position (NCC 0.74–1.00). The peaks land on their actions:
- click: 268.7 vs f269
- thump: 564.6 vs f565
- riser: 1240.9 vs the drop at f1241
- stamp: ≈1107 vs the touch at f1106–1107
- keys: one per character
A3 ✓ I re-ran `postrender_beats.py`: beats 8–92 are within ±0.59f, beat 0 is −1.07f by design, and the mean is +0.09f.
A4 ✓ The sequence works: riser (from f1171, peaking at f1241) → impact (peaking at ≈f1241–1243 with the logo) → sparkle (peaking at f1266 while the rule draws, f1257–1269).
A5 ✓ No sample is longer than 5 s. The longest, the riser (3.0 s), is given 80f and is already silent where it is cut. The marker (16f) and pencil (38f) are set explicitly; everything else is ≤1.8 s under the 90f cap. Minor: the drawer slide (1.15 s) runs about 18f past its 16f motion.
A6 ✗ The audibility check proves nothing. `analysis/sfx_audibility.py` measures the window peak of the with-BGM render, and that peak is the music: "click on note 4" is expected at −15.0 dB and "rendered" at −8.5 dB. It cannot detect masking, so DESIGN's "all 111 within 6 dB" is not an audibility result. My per-band check (music = with − without) finds:

| Entry | Start | Rise over music | Verdict |
|---|---|---|---|
| whoosh: camera to the list | f450 | +0.4 dB | masked |
| tick: count 6 | f547 | +2.7 dB | masked |
| brand-exit whoosh | f109 | +3.3 dB | weak |
| marker stroke 4 | f180 | +5.2 dB | weak |

There is no clipping (max −1.1 dBFS).
A7 ✓ UI sounds are real objects: mechanical keys, mouse clicks, sharpie and pencil, a rubber stamp, envelope and paper slides (manifest titles). There are no synthetic bleeps.
A8 ✓ Both renders have the same 1359 frames from one timeline. Decoded frames differ only by encoder noise (min PSNR 41.5 dB at f764; the difference image has no structure), and the no-BGM audio is fully explained by the SFX table.
A9 ✓ I re-measured the output offset: +1.28f and +1.27f (thump NCC 1.00, impact 0.88). It is compensated once, in `beat.ts` `OUTPUT_AUDIO_OFFSET_SEC` and `sfx.ts` `OUTPUT_AUDIO_OFFSET_F`, and `SOURCE_BEAT0` is untouched. The pipeline (Remotion 4.0.484, H.264 + AAC, 48 kHz, MP4) and date are recorded, and the post-render check shows no systematic error.
A10 ✓ All 20 files are Freesound CC0, each with page, author, licence URL, preview flag, sha256 (all match on disk), analysis and normalisation edits. The credits file is present, Remotion reads the `public/` copies, and DESIGN says the sounds were not auditioned by ear. Minor issues:
- fs-257518 (Scribble_short) is downloaded and credited but never used: DESIGN says 20 sounds, 19 are used.
- The BGM's source URL and licence exist only as prose in DESIGN.md.

### Q: technical visual quality (aesthetic-rules.md)
AR-R1 ✗ The wordmarks hold ≥1 s (f78–110; f1267–1347), but other key moments are short. Each title card's full sentence is still for only 14f before its 8f fade (f364–377, f644–657, f1013–1026), and the DRAFT postmark holds 23f (f1114–1137).
AR-R2 ✗ The rows accelerate (cues 6, 12, 17, 21, 24, 26, 27, 28) on eased flights, but the full board rests only 7f (f1083–1089) before the camera rises.
AR-R3 ✓ The opening arc lasts 3.9 s (f0–117), the name types at 3f per character (f391–427), cursor arcs take 16f, and the click comes 24f after the last character.
AR-R4 ✓ There is one whole-frame hit (a 1.2% pump on the drop, f1241). Finale frame differences stay ≤1.4 between kicks, and the camera never pumps on each beat.
AR-Q1 ✓ Every product page is a real capture; the hand-made pieces are non-replica typography at publication quality (f375, f960).
AR-Q2 ✓ PageCam uses CSS zoom, and 1:1 crops are sharp at f245 (×1.45), f410 (×2.0), f600 (×2.56, via a 5× crop of the route) and f1090 (×1.64).
AR-Q3 ✓ There is no handheld noise; holds measure 0.00 frame difference (f78–110, f919–974, f589–605).
AR-Q4 ✓ There are no per-element glints: one full-frame sweep at the finale start (f1139–1151, overlay ≤0.18) and a soft stage light. The row seams are 2px and stay inside the row.
AR-Q5 ✓ The opening has one subject (logo + wordmark) with a complete draw → press → hold → lift arc (f0–117).
AR-Q6 ✓ All dense UI shots are frontal; only the finale has a 4° crane (f1137–1177).
AR-Q7 ✓ Not applicable: there is no object close-up in the storyboard.
AR-Q8 ✗ The group photo is the energy peak (crane, stage light, specks, drop), but asks softly (feature 3) has no representative and the route appears twice, as route and pill (f1330).
AR-Q9 ✓ The rows land in their real slots (f1076, f1090), and Iris appears in her real list slot (f460–468).
AR-Q10 ✓ The letters keep the real product layout with sidebar and margin notes (f245, f715, f1130).
AR-Q11 ✗ Captions (58px), the tagline (54px) and the repo line (40px) pass. The finale cut-out text is crisp but small (stage labels ≈7px, "Held back…" ≈15px, check row ≈26px; f1330) and dimmed only 12%, so it is neither readable nor clearly texture.
AR-S1 ✓ The vocabulary is whoosh, impact, riser and sparkle plus real foley, and the BGM is a steady house track. Whether it sounds like a launch rather than a game needs listening (see Cannot verify).
AR-S2 ✓ One declarative table (`src/sfx.ts`) labels every entry. The two key samples alternate, the ticks step down 0.30 → 0.175, and the fly-ins step down 0.26 → 0.14.
AR-S3 ✓ Every SFX is derived from exported action constants, and the measured positions match the locked timeline (A2).
AR-S4 ✓ Each action has its own foley: keys per character, a deeper backspace, a marker per claim, a 38f pencil trace, the stamp. Long samples are trimmed.
AR-S5 ✓ The output offset is measured for this pipeline and subtracted in one formula; per-file peak lags come from `audio-manifest.json` `energy_peak_seconds`.
AR-C1 ✓ The copy matches each final shot and every feature shot has a caption. The soft ask carries its own words (f960), and the brand open and finale stay clean.
AR-C2 ✓ Lines name features and benefits ("Every claim quotes its source.", "An unsourced number holds the draft back.", "Checked twice, then saved to your drafts."), and title 2 leads into the fact-check.
AR-C3 ✓ Not applicable: there is no 3D annotation text.
AR-P1 ✓ QA stills are archived per shot (`out/qa/`, `out/review/frames/`).
AR-P2 ✓ Not applicable: there is no user reference. Each shot's header lists the card moves kept and adapted.
AR-P3 ✓ Not applicable: there was no ambiguous feedback to resolve.
AR-P4 ✗ Typing is the main action of two shots (name typing f391–427, error-retype f789–905) plus the opening kicker. A cursor click also stars twice (f269, f451).

## Must fix
1. **Check rows break apart in flight, f1044–1068.** Each flying row loses its top half behind the letter and page plane (f1044, f1048, f1056, f1060; also review frame f1052 at y≈350). Landed rows briefly blank out under the next flyer (f1066, f1068). Cause: `CheckedSaved` flyers render inside PageCam's `transformStyle: preserve-3d`, while the demo uses a flat container when there is no 3D key (S3, S5).
2. **Claim conflicts with the product, f1025.** "You read every email before it goes." is false in auto mode (README.md:4 and :88). Soften the line, or have the user confirm that auto mode is out of scope (P3).
3. **Finale group photo misses feature 3, f1330.** Asks softly has no representative and the route appears twice (route + pill). This breaks the outro card's rule and DESIGN §3's "one element per feature" (S4, AR-Q8, B2).
4. **Holds are shorter than the cards and storyboard require.** The check-row board rests 7f (f1083–1089; R2 needs ≥15f). The DRAFT postmark holds 23f (f1114–1137; storyboard says 30f, R1 needs ≥1 s). The route is still for only 17f after its stop (f589–605; the card needs ≥30f) (B2, B3, AR-R1, AR-R2, S3).

## Suggested
1. **Fix the audibility check.** Replace the with-BGM peak test with an SFX-to-music measure. Raise or swap the masked whoosh (from f450) and tick 6 (f547), and recheck the brand-exit whoosh (f109) and marker stroke 4 (f180) (A6).
2. **Hold the title cards longer.** Each full sentence holds 14f (f364–377, f644–657, f1013–1026); give it ≥1 s for a sound-off room (AR-R1).
3. **Remove the repeated "every claim / source" line** at f245, f1090 and f1330. For example, use "No pushy or banned phrases" as the finale's check cut-out; that also gives feature 3 a representative (F2).
4. **Make the route say "many at once."** Counts are unreadable in the sprint (f520–560), the stop shows only 1 / 2 / 1 (f600), and the caption does not mention scale (F3).
5. **Decide what the finale cut-out text is.** Either blur and dim it as texture or enlarge it to a readable size (f1330, AR-Q11).
6. **Clean up the composition seams** (S5):
   - keep the camera inside the page bounds (seams at f468 x≈365, f600 top, f1090 bottom)
   - restore the footnote gaps in the plain plate (f160)
   - make the caption card opaque, or reframe, where it slices text (f715, f245, f410)
   - remove the dark blurred smudge at the top right (f1200–1330)
7. **Show Iris arriving.** Her arrival is a 4f dissolve during a camera move (f455–459), and the dashboard's "Added Iris Nakamura" toast cited in AddPerson.tsx sits outside the frame (page y≈1033) (B2).
8. **Vary the repeated devices.** Typing leads two shots (f391–427, f789–905) and a cursor click leads two (f269, f451) (AR-P4).
9. **Soften the soft-ask → title 3 cut.** It jumps between two text cards on the same paper (f974 → f975).
10. **Bring the docs in line with the film:**
    - the storyboard says "one per beat (78–83)", but the pill lands at f1159
    - DESIGN says 20 sounds, but 19 are used (fs-257518 is unused)
    - record the BGM's source URL and licence in a file
    - record the deliberate deviations in DESIGN.md (italic-ink accent instead of the card's accent colour; proportional font instead of monospace in the typewriter shot), as aesthetic-rules requires
11. **Minor card deltas:** the draw-svg-trace hold is 36f against the card's 40f (f747–783), and the row-embed camera drift is far smaller than the card's.

## Cannot verify
1. **Anything that needs listening.** This covers:
   - whether the mix reads as a product launch rather than a game (AR-S1)
   - whether the BGM was auditioned in the cut
   - hiss or noise from the heavily boosted files (fs-648387 +38 dB, fs-596878 +30 dB, fs-85702 +27 dB, fs-687127 +27 dB)
   - whether the quiet click source (fs-687107, −9.8 dBFS) reads by ear

   I only measured these.
2. **Perceived audio-visual sync and caption reading time** for the real audience, on the actual display screen in a noisy room.
3. **Whether auto mode is in scope.** The brief and README conflict on this, and only the user can say which is right.
