// The single source of truth for timing (pipeline stage 5, workbench §3). Every bound is a beat.
import { beatF, END_BEAT } from './beat';

// The film starts at frame 0 even though beat 0 is heard ~1f later (output offset).
const startOf = (beat: number) => (beat === 0 ? 0 : beatF(beat));
const shot = (fromBeat: number, toBeat: number) => ({
  from: startOf(fromBeat),
  duration: beatF(toBeat) - startOf(fromBeat),
  fromBeat,
  toBeat,
});

export const SHOTS = {
  open: shot(0, 8),
  hero: shot(8, 22),
  title1: shot(22, 26),
  add: shot(26, 32), // 6 beats: a 13-character name at type-and-filter's 3f per character
  route: shot(32, 41),
  title2: shot(41, 45),
  check: shot(45, 53),
  soft: shot(53, 66), // 13 beats: error-retype's three speeds plus its ≥50f still ending
  title3: shot(66, 70),
  saved: shot(70, 78), // 8 beats: rows, a 15f rest, then the postmark with a 30f hold
  finale: shot(78, END_BEAT), // elements land on beats 79–83; the drop (beat 84) lands the wordmark
} as const;

export type ShotId = keyof typeof SHOTS;
export const TOTAL = beatF(END_BEAT);

/** Title-card copy: *word* marks the one accent word (italic ink, never a new colour). */
export const TITLE_CARDS = {
  title1: 'It reads their *work* / before it writes.',
  title2: 'No source? / The draft *waits* for you.',
  title3: 'By default, every email / waits for *you*.',
} as const;

/** Captions: shot-relative windows, so moving a shot moves its caption (§4.5). */
export const CAPTIONS: { shot: ShotId; at: number; until: number; text: string }[] = [
  { shot: 'hero', at: 48, until: 200, text: 'Every claim quotes its source.' },
  { shot: 'add', at: 6, until: 76, text: 'Add someone, or scan a whole faculty page.' },
  { shot: 'route', at: 8, until: 128, text: 'It reads, judges and writes for everyone on your list.' },
  { shot: 'check', at: 10, until: 114, text: 'An unsourced number holds the draft back.' },
  { shot: 'saved', at: 6, until: 112, text: 'Checked twice, then saved to your drafts.' },
];
