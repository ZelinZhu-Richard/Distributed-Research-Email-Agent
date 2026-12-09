// Shot 4: add a person. Card: type-and-filter (demos/interaction/type-and-filter).
// Kept from the demo: the camera sits close on the field (zoom 2.0) while each character
// lands every 3f (never faster: the card's first version was rejected as too quick); the caret
// is solid while typing, then blinks on an 8f cycle; ~11f breath after typing; the camera pulls
// back; a cursor of constant screen size slides to the target with a slight arc; a double
// concentric ripple (3f apart, 10f each, radius 14→54/78) confirms the click; the camera pushes
// in to hand over. Adapted: the field is the real Add-a-person dialog's Name input (the plate
// is captured empty), the target is its "Add person" button, and the hand-over is the real
// list with the new person in their slot (Q9).
import { AbsoluteFill, Easing, interpolate, useCurrentFrame } from 'remotion';
import layout from '../live-layout.json';
import { Cursor } from '../lib/Cursor';
import { lerpCam, PageCam, PageLayer, toScreen, type Cam } from '../lib/PageCam';
import { EASE, ramp } from '../lib/polish';
import { C, SANS } from '../lib/tokens';

const L = layout.add;
export const NAME = 'Iris Nakamura';
export const TYPE_START = 6;
const TYPE_END = TYPE_START + NAME.length * 3;
export const CLICK = 66;
const SWAP = CLICK + 6;
const clamp = { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' } as const;

const field = L.name;
const submit = { x: L.submit.x + L.submit.w / 2, y: L.submit.y + L.submit.h / 2 };

const CAMS: Cam[] = [
  { cx: field.x + field.w / 2 + 120, cy: field.y + field.h / 2 + 10, zoom: 2.0 }, // the Name field
  { cx: 960, cy: 540, zoom: 1.12 }, // the dialog
  // After the add: a gentle pull-back that brings in Iris's new row (top left) and the product's
  // own toast, "Added Iris Nakamura. The next run reads their page." (bottom), and lands next to
  // the route shot's opening full-page framing, so the cut between them is a small step.
  { cx: 950, cy: 548, zoom: 1.04 },
];
const camAt = (f: number): Cam => {
  let cam = lerpCam(CAMS[0], CAMS[1], ramp(f, TYPE_END + 2, 12, EASE.swift));
  cam = lerpCam(cam, CAMS[2], ramp(f, SWAP, 14, EASE.smooth));
  return cam;
};

const ptrFrom = { x: 1060, y: 690 };
const ptrAt = (f: number) => {
  const t = interpolate(f, [52, 63], [0, 1], { ...clamp, easing: Easing.bezier(0.45, 0, 0.2, 1) });
  return { x: ptrFrom.x + (submit.x - ptrFrom.x) * t, y: ptrFrom.y + (submit.y - ptrFrom.y) * t + Math.sin(t * Math.PI) * 40 };
};

export const AddPerson: React.FC = () => {
  const frame = useCurrentFrame();
  const cam = camAt(frame);
  const typed = frame < TYPE_START ? 0 : Math.min(NAME.length, Math.floor((frame - TYPE_START) / 3) + 1);
  const caretOn = frame >= TYPE_START - 2 && frame < CLICK && (frame <= TYPE_END || Math.floor((frame - TYPE_END) / 8) % 2 === 0);
  const focus = interpolate(frame, [TYPE_START - 6, TYPE_START - 2, CLICK, CLICK + 4], [0, 1, 1, 0], clamp);
  const after = frame >= SWAP ? 1 : 0; // a hard cut: the dialog closes at once in the product

  const ptr = ptrAt(frame);
  const ps = toScreen(cam, ptr.x, ptr.y);
  const ptrO = interpolate(frame, [48, 53, SWAP + 2, SWAP + 8], [0, 1, 1, 0], clamp);
  const press = interpolate(frame, [CLICK - 1, CLICK + 1, CLICK + 5], [0, 1, 0], clamp);

  return (
    <AbsoluteFill>
      <PageCam src="textures/live/add-empty.jpg" pageH={1080} cam={cam}>
        {after < 1 && (
          <>
            {/* Focus ring: the product's own :focus-visible outline (2px ink, 2px offset). */}
            <div style={{ position: 'absolute', left: field.x - 4, top: field.y - 4, width: field.w + 8, height: field.h + 8, borderRadius: 9, border: `2px solid ${C.ink}`, boxSizing: 'border-box', opacity: focus * (1 - after) }} />
            <div style={{ position: 'absolute', left: field.x + 11.4, top: field.y, height: field.h, display: 'flex', alignItems: 'center', fontFamily: SANS, fontSize: 15, color: C.ink, opacity: 1 - after }}>
              <span style={{ whiteSpace: 'pre' }}>{NAME.slice(0, typed)}</span>
              {caretOn && <span style={{ display: 'inline-block', width: 1.5, height: 19, marginLeft: 1.5, borderRadius: 1, background: C.ink }} />}
            </div>
            {[0, 1].map((r) => {
              const start = CLICK + r * 3;
              if (frame < start || frame > start + 10) return null;
              const t = interpolate(frame, [start, start + 10], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
              const rad = interpolate(t, [0, 1], [14, r === 0 ? 54 : 78]);
              return (
                <div key={r} style={{ position: 'absolute', left: submit.x - rad, top: submit.y - rad, width: rad * 2, height: rad * 2, borderRadius: '50%', boxSizing: 'border-box', border: `${r === 0 ? 2 : 1.5}px solid ${C.ink}`, opacity: 1 - t }} />
              );
            })}
          </>
        )}
        <PageLayer src="textures/live/add-after.jpg" pageH={1080} opacity={after} />
      </PageCam>
      <Cursor x={ps.x} y={ps.y} press={press} opacity={ptrO} />
    </AbsoluteFill>
  );
};
