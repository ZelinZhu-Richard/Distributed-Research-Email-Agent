// Shot 10: checked, then saved to drafts. Card: row-embed (demos/ui-entrance/row-embed).
// Kept from the demo: rows drop from the air with accelerating cues (gaps shrink each time),
// fly 12f on bezier(0.5,0,0.8,0.75) (still moving at touchdown), perspective translateY(−120·air)
// + rotateX(16°·air), scale 1.06→0.995 then a 4f press back to 1, vertical motion blur while
// falling; each slot is first covered by a patch of the page's own colour with a faint dashed
// slot frame, removed 2f after landing; a contact shadow tightens as the row nears; a 2px seam
// with feathered ends opens from the centre along the row's bottom edge (5f) and fades (8f),
// clipped inside the row; the camera drifts while rows fall. Rows land in their real slots (Q9).
// Adapted: the rows are the real "How it was checked" panel; the seam is the product's
// "passed" green; a batch rest of 15f (R2), then the camera rises to the letter's corner where
// the draft postmark lands with a true overshoot (y1 > 1) and holds ≥30f.
import React from 'react';
import { AbsoluteFill, Easing, Img, interpolate, staticFile, useCurrentFrame } from 'remotion';
import layout from '../live-layout.json';
import { lerpCam, PageCam, type Cam } from '../lib/PageCam';
import { EASE, ramp } from '../lib/polish';
import { M } from '../lib/tokens';

const L = layout.tomas;
const H = L.pageH;
const TEX = 'textures/live/tomas.jpg';
const CUES = [6, 12, 17, 21, 24, 26, 27, 28];
const FLY = 12;
const LAST_LAND = CUES[CUES.length - 1] + FLY;
export const MOVE = LAST_LAND + 8 + 15; // the last seam fades (8f), then a 15f batch rest (R2)
export const STAMP = MOVE + 12;
const FLY_EASE = Easing.bezier(0.5, 0, 0.8, 0.75);
const PANEL_BG = '#ffffff';
const GREEN = '29,106,80';
const clamp = { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' } as const;
const airOf = (f: number, cue: number) => 1 - interpolate(f, [cue, cue + FLY], [0, 1], { ...clamp, easing: FLY_EASE });

const CAMS: Cam[] = [
  { cx: 716, cy: 1296, zoom: 1.5 },
  { cx: 716, cy: 1372, zoom: 1.62 },
  { cx: 840, cy: 520, zoom: 1.5 },
];
const camAt = (f: number): Cam => {
  const drift = lerpCam(CAMS[0], CAMS[1], ramp(f, 0, LAST_LAND + 8, EASE.smooth));
  return lerpCam(drift, CAMS[2], ramp(f, MOVE, 12, M.camera));
};

const pm = L.postmark;

export const CheckedSaved: React.FC = () => {
  const frame = useCurrentFrame();
  const stamp = ramp(frame, STAMP, 10, M.land);
  const stampIn = ramp(frame, STAMP, 3, EASE.linear);
  return (
    <AbsoluteFill>
      <PageCam src="textures/live/tomas-plate.jpg" pageH={H} cam={camAt(frame)}>
        {L.rows.map((r, i) => {
          const cue = CUES[i];
          const land = cue + FLY;
          const patch = interpolate(frame, [land, land + 2], [1, 0], clamp);
          const settled = frame >= land + 4;
          let flyer: React.ReactNode = null;
          if (frame >= cue && !settled) {
            const air = airOf(frame, cue);
            const p = 1 - air;
            const scale = frame < land ? 1.06 - 0.065 * p : interpolate(frame, [land, land + 4], [0.995, 1], { ...clamp, easing: Easing.out(Easing.quad) });
            const vy = 120 * (airOf(frame - 0.5, cue) - airOf(frame + 0.5, cue));
            const mb = frame < land ? Math.min(3.2, vy * 0.22) : 0;
            flyer = (
              <div
                style={{
                  position: 'absolute', left: r.x, top: r.y, width: r.w, height: r.h, zIndex: 3,
                  opacity: interpolate(frame, [cue, cue + 3], [0, 1], clamp),
                  transform: `perspective(900px) translateY(${(-120 * air).toFixed(2)}px) rotateX(${(16 * air).toFixed(3)}deg) scale(${scale.toFixed(4)})`,
                  filter: mb > 0.25 ? `url(#check-mb-${i})` : undefined,
                }}
              >
                {mb > 0.25 && (
                  <svg width={0} height={0} style={{ position: 'absolute' }} aria-hidden>
                    <filter id={`check-mb-${i}`} x="-5%" y="-30%" width="110%" height="160%">
                      <feGaussianBlur stdDeviation={`0 ${mb.toFixed(2)}`} />
                    </filter>
                  </svg>
                )}
                <div style={{ position: 'absolute', inset: 0, borderRadius: 6, overflow: 'hidden', background: PANEL_BG, boxShadow: `0 ${(28 * air).toFixed(1)}px ${(52 * air).toFixed(1)}px -${(8 * air).toFixed(1)}px rgba(26,33,71,${(0.24 * air).toFixed(3)})` }}>
                  <Img src={staticFile(`textures/live/tomas-check${i + 1}.png`)} style={{ position: 'absolute', inset: 0, width: r.w, height: r.h }} />
                </div>
              </div>
            );
          }
          let seam: React.ReactNode = null;
          if (frame >= land && frame < land + 8) {
            const spread = interpolate(frame, [land, land + 5], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
            const op = interpolate(frame, [land, land + 2, land + 8], [1, 1, 0], clamp);
            const w = r.w * spread;
            seam = (
              <div style={{ position: 'absolute', left: r.x + (r.w - w) / 2, top: r.y + r.h - 1, width: w, height: 2, borderRadius: 1, zIndex: 4, opacity: op, background: `linear-gradient(90deg, rgba(${GREEN},0) 0%, rgba(${GREEN},1) 18%, rgba(${GREEN},1) 82%, rgba(${GREEN},0) 100%)` }} />
            );
          }
          return (
            <React.Fragment key={i}>
              {patch > 0 && (
                <div style={{ position: 'absolute', left: r.x - 4, top: r.y - 3, width: r.w + 8, height: r.h + 6, background: PANEL_BG, opacity: patch, zIndex: 1 }}>
                  <div style={{ position: 'absolute', left: 4, top: 3, width: r.w, height: r.h, borderRadius: 5, border: '1px dashed rgba(26,33,71,0.18)', boxSizing: 'border-box' }} />
                </div>
              )}
              {settled && <Img src={staticFile(TEX)} style={{ position: 'absolute', left: 0, top: 0, width: 1920, height: H, clipPath: `inset(${r.y}px ${1920 - r.x - r.w}px ${H - r.y - r.h}px ${r.x}px)` }} />}
              {flyer}
              {seam}
            </React.Fragment>
          );
        })}
        {stampIn > 0 && (
          <Img
            src={staticFile('textures/live/tomas-postmark.png')}
            style={{ position: 'absolute', left: pm.x, top: pm.y, width: pm.w, height: pm.h, opacity: stampIn, transform: `scale(${(1.35 - 0.35 * stamp).toFixed(4)})`, transformOrigin: '50% 50%' }}
          />
        )}
      </PageCam>
    </AbsoluteFill>
  );
};
