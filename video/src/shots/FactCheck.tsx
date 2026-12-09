// Shot 7: the fact-check holds a draft back. Card: draw-svg-trace (demos/ui-entrance/draw-svg-trace).
// Kept from the demo: registration marks grow at the four corners first (0–12f, 2f apart); a
// line with a visible pen (three tapering dashes + a solid tip with a drop shadow) traces the
// outline in ~36–40f on inOut cubic; the close is a 2f darken-and-thicken (no glow on white),
// falling back over 6f, while the marks pop outward and fade; the trace hands over to the
// element's own border and its contents ink in only after the line closes; the same pen draws
// one underline under one key word in 18f (out cubic); a long hold with a 0.9% push.
// Adapted: the element is the real "Held back" box on Helen's draft, traced in red pencil along
// its own uneven corner radii (4/10/6/12px, as in app.css), and the key word is the unsourced
// "2019", underlined with a wavy pencil line like the dashboard's.
import { AbsoluteFill, Easing, interpolate, useCurrentFrame } from 'remotion';
import layout from '../live-layout.json';
import { PageCam, PageClip } from '../lib/PageCam';
import { EASE, ramp } from '../lib/polish';
import { C } from '../lib/tokens';

const L = layout.helen;
const BOX = L.held;
const FLAG = L.flag;
const RADII = [4, 10, 6, 12]; // top-left, top-right, bottom-right, bottom-left
export const TRACE0 = 8, TRACE1 = 44;
export const UL0 = 60, UL1 = 78;
const DARK = '#6e0f14';
const clamp = { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' } as const;

// The border's centre line (1.5px border → inset 0.75px), clockwise from the top-left corner.
const inset = 0.75;
const bx = BOX.x + inset, by = BOX.y + inset, bw = BOX.w - inset * 2, bh = BOX.h - inset * 2;
const [tl, tr, br, bl] = RADII.map((r) => r - inset);
const OUTLINE =
  `M${bx + tl},${by} H${bx + bw - tr} A${tr},${tr} 0 0 1 ${bx + bw},${by + tr} V${by + bh - br} ` +
  `A${br},${br} 0 0 1 ${bx + bw - br},${by + bh} H${bx + bl} A${bl},${bl} 0 0 1 ${bx},${by + bh - bl} ` +
  `V${by + tl} A${tl},${tl} 0 0 1 ${bx + tl},${by} Z`;

// Point at fraction u of the outline's length (same start and direction as OUTLINE).
const outlinePoint = (u: number): [number, number] => {
  const arc = (r: number) => (Math.PI * r) / 2;
  const segs: [number, (k: number) => [number, number]][] = [
    [bw - tl - tr, (k) => [bx + tl + k * (bw - tl - tr), by]],
    [arc(tr), (k) => [bx + bw - tr + tr * Math.sin((k * Math.PI) / 2), by + tr - tr * Math.cos((k * Math.PI) / 2)]],
    [bh - tr - br, (k) => [bx + bw, by + tr + k * (bh - tr - br)]],
    [arc(br), (k) => [bx + bw - br + br * Math.cos((k * Math.PI) / 2), by + bh - br + br * Math.sin((k * Math.PI) / 2)]],
    [bw - br - bl, (k) => [bx + bw - br - k * (bw - br - bl), by + bh]],
    [arc(bl), (k) => [bx + bl - bl * Math.sin((k * Math.PI) / 2), by + bh - bl + bl * Math.cos((k * Math.PI) / 2)]],
    [bh - bl - tl, (k) => [bx, by + bh - bl - k * (bh - bl - tl)]],
    [arc(tl), (k) => [bx + tl - tl * Math.cos((k * Math.PI) / 2), by + tl - tl * Math.sin((k * Math.PI) / 2)]],
  ];
  let s = (((u % 1) + 1) % 1) * segs.reduce((a, [len]) => a + len, 0);
  for (const [len, at] of segs) {
    if (s <= len) return at(len > 0 ? s / len : 0);
    s -= len;
  }
  return [bx + tl, by];
};

// A hand-drawn wavy underline under "2019" (period ~6px, ±2.2px), drawn left to right.
const ulY = FLAG.y + FLAG.h + 3;
const UNDERLINE = (() => {
  const x0 = FLAG.x - 1, x1 = FLAG.x + FLAG.w + 1;
  let d = `M${x0},${ulY}`;
  for (let x = x0, k = 0; x < x1; x += 3, k++) d += ` Q${x + 1.5},${ulY + (k % 2 ? 2.2 : -2.2)} ${x + 3},${ulY}`;
  return d;
})();

const cam = { cx: 716, cy: 596, zoom: 1.55 };

export const FactCheck: React.FC = () => {
  const frame = useCurrentFrame();
  const p = interpolate(frame, [TRACE0, TRACE1], [0, 1], { ...clamp, easing: Easing.inOut(Easing.cubic) });
  const flash = frame < TRACE1 + 2 ? ramp(frame, TRACE1, 2, EASE.linear) : 1 - ramp(frame, TRACE1 + 2, 6, EASE.out);
  const strokeW = 4 + flash * 3.2;
  const traceOp = 1 - ramp(frame, TRACE1 + 6, 10, EASE.linear);
  const inkIn = ramp(frame, TRACE1 + 2, 12, EASE.out);
  const penOp = interpolate(p, [0, 0.02, 0.97, 0.995], [0, 1, 1, 0], clamp);
  const [nx, ny] = outlinePoint(p);
  const marksIn = (k: number) => ramp(frame, k * 2, 12, EASE.snappy);
  const marksPop = ramp(frame, TRACE1, 10, EASE.out);
  const marksOp = 1 - ramp(frame, TRACE1 + 2, 12, EASE.out);
  const up = interpolate(frame, [UL0, UL1], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
  const upenOp = interpolate(up, [0, 0.04, 0.92, 0.99], [0, 1, 1, 0], clamp);
  const push = 1 + 0.009 * ramp(frame, UL1, 36, EASE.smooth);

  return (
    <AbsoluteFill>
      <PageCam src="textures/live/helen-plate.jpg" pageH={L.pageH} cam={{ ...cam, zoom: cam.zoom * push }}>
        {/* the box's real contents and border ink in once the line closes */}
        <div style={{ transform: `translateY(${((1 - inkIn) * 6).toFixed(2)}px)` }}>
          <PageClip src="textures/live/helen.jpg" pageH={L.pageH} box={BOX} pad={3} opacity={inkIn} />
        </div>
        <svg width={1920} height={L.pageH} style={{ position: 'absolute', left: 0, top: 0, overflow: 'visible' }}>
          {marksOp > 0.001 &&
            [[BOX.x, BOX.y, -1, -1], [BOX.x + BOX.w, BOX.y, 1, -1], [BOX.x + BOX.w, BOX.y + BOX.h, 1, 1], [BOX.x, BOX.y + BOX.h, -1, 1]].map(([x, y, sx, sy], k) => {
              const t = marksIn(k);
              const off = 12 + 10 * marksPop;
              const len = 22 * t;
              const ox = x + sx * off, oy = y + sy * off;
              return (
                <g key={k} stroke={C.soft} strokeWidth={1.4} strokeLinecap="round" opacity={t * marksOp}>
                  <line x1={ox} y1={oy} x2={ox - sx * len} y2={oy} />
                  <line x1={ox} y1={oy} x2={ox} y2={oy - sy * len} />
                </g>
              );
            })}
          {traceOp > 0.001 && (
            <g opacity={traceOp}>
              <path d={OUTLINE} fill="none" stroke={flash > 0.5 ? DARK : C.pencil} strokeWidth={strokeW} pathLength={1} strokeDasharray="1" strokeDashoffset={1 - p} strokeLinecap="round" />
              {penOp > 0 &&
                [
                  { len: 0.04, w: 4.3 },
                  { len: 0.024, w: 5.3 },
                  { len: 0.011, w: 6.4 },
                ].map(({ len, w }, k) => (
                  <path key={k} d={OUTLINE} fill="none" stroke={C.pencil} strokeWidth={w} opacity={penOp} pathLength={1} strokeDasharray={`${len} ${1 - len}`} strokeDashoffset={len - p} strokeLinecap="round" />
                ))}
              {penOp > 0 && (
                <g opacity={penOp}>
                  <circle cx={nx + 1} cy={ny + 2.6} r={6.5} fill="rgba(26,33,71,0.16)" />
                  <circle cx={nx} cy={ny} r={5} fill={C.pencil} />
                </g>
              )}
            </g>
          )}
          {up > 0.001 && (
            <>
              <path d={UNDERLINE} fill="none" stroke={C.pencil} strokeWidth={1.6} strokeLinecap="round" pathLength={1} strokeDasharray="1" strokeDashoffset={1 - up} />
              {upenOp > 0 && <path d={UNDERLINE} fill="none" stroke={C.pencil} strokeWidth={2.6} strokeLinecap="round" pathLength={1} strokeDasharray="0.12 0.88" strokeDashoffset={0.12 - up} opacity={upenOp} />}
            </>
          )}
        </svg>
      </PageCam>
    </AbsoluteFill>
  );
};
