// The SFX table (sound-design §4): one declarative list, every entry pinned relative to its shot
// (§4.5) and placed so the sound's own peak lands on the action: from = target − peak lag −
// output offset (§4.6). Peak lags come from audio-manifest.json (measured, 10 ms windows).
// Sources: Freesound, CC0; see public/audio/sfx/FREESOUND-CREDITS.md. Not auditioned by ear;
// chosen by source match and measured, then checked in the render.
import manifest from '../public/audio/sfx/audio-manifest.json';
import { beatF, DROP_BEAT } from './beat';
import { CLICK as ADD_CLICK, NAME, TYPE_START } from './shots/AddPerson';
import { MOVE, STAMP } from './shots/CheckedSaved';
import { TRACE0, TRACE1, UL0, UL1 } from './shots/FactCheck';
import { ELS } from './shots/Finale';
import { CLAIM_GAP, DRAW, DRAWER_AT, clickAt as HERO_CLICK } from './shots/HeroLetter';
import { popFrame, STOP_AT, TRAVEL_END } from './shots/RouteRun';
import { DS, RS, T1, TEXT1, TEXT2 } from './shots/SoftAsk';
import { SHOTS } from './timeline';

/** Measured after rendering (§4.6): AAC priming, 2048 samples at 48 kHz (see beat.ts). Frames. */
export const OUTPUT_AUDIO_OFFSET_F = (2048 / 48000) * 30;

const PEAK_F: Record<string, number> = Object.fromEntries(
  manifest.assets.map((a) => [a.file, a.analysis.energy_peak_seconds * 30]),
);

export type Sfx = { from: number; src: string; volume: number; durationInFrames?: number; label: string };

const at = (target: number, file: string, volume: number, label: string, durationInFrames?: number): Sfx => ({
  from: Math.max(0, Math.round(target - (PEAK_F[file] ?? 0) - OUTPUT_AUDIO_OFFSET_F)),
  src: `audio/sfx/${file}`,
  volume,
  durationInFrames,
  label,
});

const KEYS = ['fs-766639.mp3', 'fs-378085.mp3']; // two key samples, alternated (S2)
const BACKSPACE = 'fs-789630.mp3'; // a deeper key, for deleting

const keystrokes = (base: number, frames: number[], volume: number, label: string, file?: string) =>
  frames.map((f, i) => at(base + f, file ?? KEYS[i % 2], volume * (i % 2 ? 0.9 : 1), `${label} ${i + 1}`));

const { open, hero, title1, add, route, title2, check, soft, title3, saved, finale } = SHOTS;

export const SFX: Sfx[] = [
  // 1 Brand open
  at(open.from + 8, 'fs-683424.mp3', 0.35, 'pen draws the logo'),
  at(open.from + 34, 'fs-648387.mp3', 0.28, 'wordmark presses onto the paper'),
  at(open.from + 116, 'fs-816261.mp3', 0.6, 'whoosh: brand lifts away into the dashboard'),

  // 2 Hero: highlighter strokes, a click, the source drawer
  at(hero.from + 24, 'fs-389590.mp3', 0.45, 'whoosh: camera flies to the letter'),
  ...[0, 1, 2, 3].map((k) => at(hero.from + DRAW + k * CLAIM_GAP + 3, k % 2 ? 'fs-687127.mp3' : 'fs-321137.mp3', 0.46 - k * 0.02, `marker stroke, claim ${k + 1}`, 16)),
  at(hero.from + HERO_CLICK, 'fs-687107.mp3', 0.6, 'click on note 4'),
  at(hero.from + DRAWER_AT + 10, 'fs-444431.mp3', 0.38, 'source drawer slides in'),

  // Title cards: one sound for all three (S2)
  ...[title1, title2, title3].map((t, i) => at(t.from + 8, 'fs-648387.mp3', 0.3, `title card ${i + 1} presses in`)),

  // 4 Add a person: a keystroke per character, then the click
  ...keystrokes(add.from, Array.from({ length: NAME.length }, (_, i) => TYPE_START + i * 3), 0.45, `typing "${NAME}"`),
  at(add.from + ADD_CLICK, 'fs-687107.mp3', 0.75, 'click: Add person'),
  at(add.from + ADD_CLICK + 13, 'fs-816261.mp3', 0.5, 'whoosh: pull back to the list (peaks mid-move)'),

  // 5 Route: dive, a tick per count, thump at the hard stop
  at(route.from + 20, 'fs-389590.mp3', 0.6, 'whoosh: dive to the route'),
  ...Array.from({ length: STOP_AT + 1 }, (_, k) =>
    at(route.from + popFrame(k), k % 2 ? 'fs-596878.mp3' : 'fs-766639.mp3', 0.8 - k * 0.02, `tick: count ${k + 1} rolls in`),
  ),
  at(route.from + TRAVEL_END, 'fs-683031.mp3', 0.42, 'thump: hard stop on In Gmail drafts'),

  // 7 Fact-check: pencil trace and underline
  // A continuous texture, not a hit: it starts with the trace and lasts as long (38f).
  { from: check.from + TRACE0 - Math.round(OUTPUT_AUDIO_OFFSET_F), src: 'audio/sfx/fs-85702.mp3', volume: 0.7, durationInFrames: 38, label: 'red pencil traces the held-back box' },
  at(check.from + UL0 + 8, 'fs-683424.mp3', 0.6, 'pencil underlines "2019"'),

  // 8 Asks softly: type, hesitate, delete (deeper key), retype
  ...keystrokes(soft.from, Array.from({ length: TEXT1.length }, (_, i) => T1 + i * 2), 0.48, `typing "${TEXT1}"`),
  ...keystrokes(soft.from, Array.from({ length: TEXT1.length }, (_, i) => Math.round(DS + i * 1.5)), 0.45, 'backspace', BACKSPACE),
  ...keystrokes(soft.from, Array.from({ length: TEXT2.length }, (_, i) => Math.round(RS + i * 1.5)), 0.55, `typing "${TEXT2}"`),

  // 10 Checked, then saved
  at(saved.from + 10, 'fs-648387.mp3', 0.26, 'check rows begin to fall into place'),
  at(saved.from + MOVE + 4, 'fs-816261.mp3', 0.3, 'whoosh: camera rises to the letter'),
  at(saved.from + STAMP + 4, 'fs-470710.mp3', 0.55, 'rubber stamp: DRAFT postmark'),

  // 11 Finale: fly-ins, then riser → impact → sparkle around the drop
  ...ELS.map((el, k) => at(finale.from + el.land - 4, k % 2 ? 'fs-389590.mp3' : 'fs-372899.mp3', 0.46 - k * 0.02, `swoosh: ${el.key} flies in`)),
  at(beatF(DROP_BEAT), 'fs-859482.mp3', 0.45, 'riser peaks on the drop', 80),
  at(beatF(DROP_BEAT), 'fs-755057.mp3', 0.55, 'impact: logo presses in on the drop'),
  at(beatF(DROP_BEAT) + 26, 'fs-879797.mp3', 0.15, 'sparkle: the rule draws out'),
];

/**
 * Music ducking under the quiet foley (sound-design: the mix serves the action). Measured with
 * analysis/sfx_audibility.py: without it, the typing, the backspaces and the pencil sit under
 * the music in their own bands, and error-retype's three speeds must be heard. Each window is
 * derived from its shot's action frames; the gain ramps over `ramp` frames at each end.
 */
export const MUSIC_DUCKS: { from: number; to: number; gain: number; ramp: number; label: string }[] = [
  { from: add.from + TYPE_START - 4, to: add.from + ADD_CLICK + 6, gain: 0.7, ramp: 6, label: 'name typing and the Add click' },
  { from: route.from + popFrame(0) - 2, to: route.from + popFrame(STOP_AT) + 4, gain: 0.75, ramp: 6, label: 'route counts roll in' },
  { from: check.from + TRACE0 - 4, to: check.from + Math.max(TRACE1, UL1) + 4, gain: 0.7, ramp: 6, label: 'red pencil' },
  { from: soft.from + T1 - 8, to: soft.from + RS + Math.ceil(TEXT2.length * 1.5) + 6, gain: 0.5, ramp: 10, label: 'type, hesitate, delete, retype' },
];

/** The music's gain at frame f from the ducks above (1 outside them). */
export const musicDuck = (f: number): number =>
  MUSIC_DUCKS.reduce((g, d) => {
    const into = Math.min(1, Math.max(0, (f - (d.from - d.ramp)) / d.ramp));
    const out = Math.min(1, Math.max(0, (d.to + d.ramp - f) / d.ramp));
    return g * (1 - (1 - d.gain) * Math.min(into, out));
  }, 1);
