// Shot 8: it asks softly. Card: typewriter-moves · error-retype (demos/typography/typewriter-moves).
// Kept from the demo (the card's "命门": three audibly different speeds): type the weak line at
// 2f per character → hesitate 16f with the cursor blinking twice (4f half-period) → backspace
// at 1.5f per character → retype the better line at 1.5f with no hesitation; the cursor is
// solid while typing or deleting, blinks twice (5f half-period) when done, then is removed;
// ≥50f of true stillness at the end. Characters are frame-exact (no easing). Used once.
// Adapted: the drama is the product's tone rule. The pushy ask is replaced by a humble one, on
// a sheet of the product's letter paper lying on its linen desk, in Charter. The line is left-anchored, so appended characters never
// reflow the ones before them. The demo's marker underlay is dropped: highlighter yellow is
// reserved for claims.
import { AbsoluteFill, staticFile, useCurrentFrame } from 'remotion';
import { Desk } from '../lib/Desk';
import { EASE, ramp } from '../lib/polish';
import { C, SERIF, shadow } from '../lib/tokens';

const GREETING = 'Dear Professor Okafor,';
export const TEXT1 = 'Reply by Friday.';
export const TEXT2 = 'Would you be open to a chat?';
const AFTER = 'I would completely understand if not.';

export const T1 = 6;
const PAUSE = T1 + (TEXT1.length - 1) * 2; // typed
export const DS = PAUSE + 16; // start deleting
export const RS = DS + Math.ceil(TEXT1.length * 1.5) + 3; // retype after a 3f beat
const TYPE2_END = RS + (TEXT2.length - 1) * 1.5;
const CURSOR_OFF = TYPE2_END + 20;
export const SOFT_ASK_LAST_CHANGE = Math.max(CURSOR_OFF, TYPE2_END + 18);

const SIZE = 92;
const SHEET = { x: 150, y: 250, w: 1620, h: 520 };
const PAD = 110;

const cursorOn = (f: number) => {
  if (f >= CURSOR_OFF || f < T1 - 2) return false;
  if (f >= TYPE2_END) return Math.floor((f - TYPE2_END) / 5) % 2 === 0;
  if (f >= DS) return true;
  if (f >= PAUSE) return Math.floor((f - PAUSE) / 4) % 2 === 0;
  return true;
};

export const SoftAsk: React.FC = () => {
  const f = useCurrentFrame();
  const n1 = f < T1 ? 0 : Math.min(TEXT1.length, Math.floor((f - T1) / 2) + 1);
  const removed = f < DS ? 0 : Math.min(TEXT1.length, Math.floor((f - DS) / 1.5) + 1);
  const n2 = f < RS ? 0 : Math.min(TEXT2.length, Math.floor((f - RS) / 1.5) + 1);
  const shown = n2 > 0 ? TEXT2.slice(0, n2) : TEXT1.slice(0, Math.max(0, n1 - removed));
  const greet = ramp(f, 0, 10, EASE.out);
  const after = ramp(f, TYPE2_END + 4, 14, EASE.out);
  return (
    <AbsoluteFill>
      <Desk />
      {/* A sheet of the product's letter paper on its linen desk: the email being written. */}
      <div
        style={{
          position: 'absolute', left: SHEET.x, top: SHEET.y, width: SHEET.w, height: SHEET.h, borderRadius: 4, overflow: 'hidden',
          backgroundColor: C.sheet, backgroundImage: `url(${staticFile('textures/paper.jpg')})`, backgroundSize: '1920px 1080px',
          boxShadow: shadow(40),
        }}
      >
        <div style={{ position: 'absolute', left: PAD, top: 96, fontFamily: SERIF, fontSize: 48, color: C.soft, opacity: greet }}>{GREETING}</div>
        <div style={{ position: 'absolute', left: PAD, top: 186, height: SIZE * 1.2, display: 'flex', alignItems: 'center', fontFamily: SERIF, fontSize: SIZE, fontWeight: 700, color: C.ink, letterSpacing: '-0.015em', whiteSpace: 'pre' }}>
          <span>{shown}</span>
          {cursorOn(f) && <span style={{ display: 'inline-block', width: 6, height: SIZE * 0.95, marginLeft: 6, borderRadius: 3, background: C.ink }} />}
        </div>
        <div style={{ position: 'absolute', left: PAD, top: 330, fontFamily: SERIF, fontStyle: 'italic', fontSize: 52, color: C.soft, opacity: after, transform: `translateY(${((1 - after) * 10).toFixed(2)}px)` }}>{AFTER}</div>
      </div>
    </AbsoluteFill>
  );
};
