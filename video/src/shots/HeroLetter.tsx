// Shot 2: every claim quotes its source. Card: cursor-flyover (demos/camera/cursor-flyover).
// Kept from the demo: camera ease bezier(0.55,0,0.18,1); the cursor leads (16f swift arc, 2f
// earlier start, lands ~6f before the camera); hop ~8% on station-to-station flights; click
// 3f press + overshoot; 80px ring ripple over 18f; station pauses ≥15f; speed blur ≤0.09.
// Adapted: two stations on the real dashboard (claim 2, then note 4, whose click opens the
// source drawer), after the signature highlighter strokes draw each claim (the film's one
// highlighter hero moment).
import { AbsoluteFill, Img, staticFile, useCurrentFrame } from 'remotion';
import layout from '../live-layout.json';
import { Cursor, Ripple } from '../lib/Cursor';
import { lerpCam, PageCam, PageClip, PageLayer, toScreen, type Cam } from '../lib/PageCam';
import { EASE, SpeedBlur, mix, ramp } from '../lib/polish';
import { M, shadow } from '../lib/tokens';

const L = layout.maya;
const H = L.pageH;
const TEX = (name: string) => `textures/live/${name}.jpg`;

const CAMS: Cam[] = [
  { cx: 960, cy: 560, zoom: 0.9 }, // overview
  { cx: 880, cy: 780, zoom: 1.28 }, // the letter and its margin
  { cx: 880, cy: 748, zoom: 1.45 }, // station 1: claim 2 and note 2
  { cx: 1010, cy: 930, zoom: 1.32 }, // station 2: note 4
  { cx: 1090, cy: 790, zoom: 1.3 }, // the letter beside the open drawer
];
const FLY = 16; // overview → letter
export const DRAW = 38; // first highlighter stroke
const STROKE = 7; // frames per highlighted line
export const CLAIM_GAP = 10;
const LEG = [90, 128]; // cursor starts each station
export const clickAt = LEG[1] + 22; // the note-4 click, as in the demo (leg start + 22)
export const DRAWER_AT = clickAt + 2;
const BACK = DRAWER_AT;

const camAt = (f: number): Cam => {
  let cam = { ...CAMS[0], zoom: CAMS[0].zoom * mix(0.96, 1, ramp(f, 0, FLY, EASE.snappy)) };
  cam = lerpCam(cam, CAMS[1], ramp(f, FLY, 20, M.camera));
  let hop = 0;
  LEG.forEach((start, k) => {
    const u = ramp(f, start + 2, 18, M.camera);
    cam = lerpCam(cam, CAMS[k + 2], u);
    if (u > 0 && u < 1) hop = 0.08 * Math.sin(Math.PI * u);
  });
  cam = lerpCam(cam, CAMS[4], ramp(f, BACK, 20, EASE.smooth));
  return { ...cam, zoom: cam.zoom * (1 - hop) * (1 + 0.012 * ramp(f, BACK + 20, 40, EASE.smooth)) };
};

// Cursor targets in page px: claim 2's first line, then note 4's quote.
const claim2 = L.claims[1].lines[0];
const TARGETS = [
  { x: claim2.x + claim2.w * 0.45, y: claim2.y + claim2.h * 0.55 },
  { x: L.notes[3].x + 120, y: L.notes[3].y + 52 },
];
const cursorAt = (f: number) => {
  let x = CAMS[1].cx + 60, y = CAMS[1].cy + 40;
  LEG.forEach((start, k) => {
    const u = ramp(f, start, 16, EASE.swift);
    const to = TARGETS[k];
    const dx = to.x - x, dy = to.y - y;
    const len = Math.max(1, Math.hypot(dx, dy));
    const bow = Math.sin(Math.PI * u) * Math.min(90, len * 0.12);
    const nx = mix(x, to.x, u) + (-dy / len) * bow;
    const ny = mix(y, to.y, u) + (dx / len) * bow;
    x = nx;
    y = ny;
  });
  return { x, y };
};

// Each claim's lines in reading order, with the frame its stroke starts.
const STROKES = L.claims.flatMap((c, k) =>
  c.lines.map((line, j) => ({ n: c.n, line, start: DRAW + k * CLAIM_GAP + j * STROKE })),
);
const claimDone = (n: number) => Math.max(...STROKES.filter((s) => s.n === n).map((s) => s.start + STROKE));

export const HeroLetter: React.FC = () => {
  const f = useCurrentFrame();
  const cam = camAt(f);
  const scr = (t: number) => {
    const c = camAt(t);
    return { x: 960 - c.cx * c.zoom, y: 540 - c.cy * c.zoom };
  };
  const a = scr(f + 0.5), b = scr(f - 0.5);

  const drawn = f >= claimDone(4) + 8; // every stroke and note finished: switch to the lit capture
  const h2 = ramp(f, LEG[0] + 18, 4, EASE.out) * (1 - ramp(f, LEG[1] + 16, 4, EASE.out));
  const h4 = ramp(f, LEG[1] + 16, 4, EASE.out);

  const cur = cursorAt(f);
  const cs = toScreen(cam, cur.x, cur.y);
  const pf = f - clickAt;
  const press = pf > -2 && pf < 8 ? (pf < 1 ? ramp(pf, -2, 3, EASE.swift) : 1 - ramp(pf, 1, 6, EASE.overshoot)) : 0;
  const cursorIn = ramp(f, LEG[0] - 8, 6, EASE.out);

  const drawer = ramp(f, DRAWER_AT, 16, M.enter);
  const DS = 1.3; // the drawer is fixed to the viewport in the product, so it doesn't zoom

  return (
    <AbsoluteFill>
      <SpeedBlur vx={a.x - b.x} vy={a.y - b.y} amount={0.09} max={8}>
        <PageCam src={TEX(drawn ? 'maya' : 'maya-plain')} pageH={H} cam={cam}>
          {!drawn &&
            STROKES.map((s, i) => (
              <PageClip
                key={i}
                src={TEX('maya')}
                pageH={H}
                box={s.line}
                pad={2}
                reveal={ramp(f, s.start, STROKE, EASE.swift)}
              />
            ))}
          {!drawn &&
            L.notes.map((note, i) => (
              <PageClip key={`n${i}`} src={TEX('maya')} pageH={H} box={note} pad={4} opacity={ramp(f, claimDone(i + 1), 8, EASE.out)} />
            ))}
          <PageLayer src={TEX('maya-h2')} pageH={H} opacity={h2} />
          <PageLayer src={TEX('maya-h4')} pageH={H} opacity={h4} />
        </PageCam>
      </SpeedBlur>

      {drawer > 0 && (
        <div
          style={{
            position: 'absolute',
            top: 0,
            right: 0,
            width: L.drawer.w * DS,
            height: 1080,
            overflow: 'hidden',
            transform: `translateX(${((1 - drawer) * 104).toFixed(2)}%)`,
            boxShadow: shadow(40),
          }}
        >
          <Img src={staticFile('textures/live/maya-drawer.png')} style={{ width: L.drawer.w * DS, height: L.drawer.h * DS, maxWidth: 'none' }} />
        </div>
      )}

      <Ripple x={cs.x} y={cs.y} p={pf >= 0 ? pf / 18 : -1} />
      <Cursor x={cs.x} y={cs.y} press={press} opacity={cursorIn} />
    </AbsoluteFill>
  );
};
