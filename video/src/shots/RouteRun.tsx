// Shot 5: the route during a run. Card: timeline-travel (demos/data/timeline-travel).
// Kept from the demo: a still start; a horizontal travel whose speed is remapped
// [0,0.15,0.88,1]→[0,0.055,0.9,1] (inOut quad: slow start, sprint, hard brake); each stop's
// information pops 6f before the camera centre reaches it; horizontal speed blur only in the
// sprint (0.16, max 9); a hard stop and a 1→1.28 push over 10f (out cubic); ≥30f of stillness
// budgeted before the travel. Adapted: the axis is the dashboard's real route of stages during
// the sample run, the "cards" are each stage's count rolling in (DigitRoll), and the still
// start is the whole page so the live "Sample run" pill is seen first. The route itself is a
// 5x crop, so text stays sharp at the push (Q2).
import { AbsoluteFill, Easing, Img, interpolate, staticFile, useCurrentFrame } from 'remotion';
import layout from '../live-layout.json';
import { DigitRoll } from '../lib/DigitRoll';
import { lerpCam, PageCam, type Cam } from '../lib/PageCam';
import { EASE, SpeedBlur, ramp } from '../lib/polish';
import { C } from '../lib/tokens';

const L = layout.run;
const ROUTE_Y = L.route.y + L.route.h / 2;
const STILL_END = 12;
const DIVE_END = 26;
export const TRAVEL_END = 84;
const PUSH_END = 94;
const START_X = L.stops[0].x + 105;
export const STOP_AT = 5; // "In Gmail drafts"
const END_X = L.stops[STOP_AT].x + L.stops[STOP_AT].w / 2;
const ZOOM = 2.0;
const clamp = { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' } as const;

const travelX = (f: number) => {
  const t = interpolate(f, [DIVE_END, TRAVEL_END], [0, 1], clamp);
  const eased = interpolate(t, [0, 0.15, 0.88, 1], [0, 0.055, 0.9, 1], { easing: Easing.inOut(Easing.quad) });
  return START_X + eased * (END_X - START_X);
};

const camAt = (f: number): Cam => {
  const still: Cam = { cx: 960, cy: 540, zoom: 1 };
  const dive: Cam = { cx: START_X, cy: Math.max(540 / ZOOM, ROUTE_Y + 40), zoom: ZOOM };
  if (f < DIVE_END) return lerpCam(still, dive, ramp(f, STILL_END, DIVE_END - STILL_END, EASE.swift));
  const push = interpolate(f, [TRAVEL_END, PUSH_END], [1, 1.28], { ...clamp, easing: Easing.out(Easing.cubic) });
  const zoom = ZOOM * push;
  return { cx: travelX(f), cy: Math.max(540 / zoom, ROUTE_Y + 40), zoom }; // page top stays at frame top
};

// Each count pops 6f before the camera centre reaches its stop; stops past the brake pop in turn.
export const popFrame = (i: number) => {
  const x = L.stops[i].x + Math.min(40, L.stops[i].w / 2);
  for (let f = DIVE_END; f <= TRAVEL_END; f++) if (travelX(f) >= x) return f - 6;
  return TRAVEL_END - 18 + (i - STOP_AT) * 2; // stops past the brake: roll in as they come into view
};

const countColor = (i: number, v: string) => (v === '0' ? C.rule : i === 7 ? C.pencil : C.ink);

export const RouteRun: React.FC = () => {
  const frame = useCurrentFrame();
  const cam = camAt(frame);
  const vx = -(camAt(frame + 0.5).cx - camAt(frame - 0.5).cx) * cam.zoom;
  return (
    <AbsoluteFill>
      <SpeedBlur vx={vx} amount={0.16} max={9}>
        <PageCam src="textures/live/run-plate.jpg" pageH={1080} cam={cam}>
          {L.routeHi.map((b, k) => (
            <Img key={k} src={staticFile(`textures/live/run-route-hi${k + 1}-plate.jpg`)} style={{ position: 'absolute', left: b.x, top: b.y, width: b.w, height: b.h }} />
          ))}
          {L.counts.map((c, i) => (
            <div key={i} style={{ position: 'absolute', left: c.x, top: c.y - 2, height: 28, opacity: ramp(frame, popFrame(i), 3, EASE.linear) }}>
              <DigitRoll value={L.countValues[i]} delay={popFrame(i)} fontSize={24} color={countColor(i, L.countValues[i])} frame={frame} />
            </div>
          ))}
        </PageCam>
      </SpeedBlur>
    </AbsoluteFill>
  );
};
