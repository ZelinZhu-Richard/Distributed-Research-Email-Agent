// Shot 11: finale. Card: outro-group-photo-launch (demos/outro/outro-group-photo-launch).
// Kept from the demo: one element from every feature shown flies in from its own side (12f,
// bezier(0.34,1.4,0.44,1): a true overshoot, y1 > 1), rotation settling within ±5°, scale
// ×1.12→1, directional speed blur (0.3 per px/f, max 22), a contact-shadow press of 1.5% on
// landing; the page behind defocuses (blur 0→14 over 24f); a crane of rotateX 4°→0 and scale
// 1.06→1 over 40f, then a slow push from zero speed; a light sweep at the start; the cast
// recedes (−12% opacity, −8% saturation) as the wordmark arrives; the logo presses 4f before
// the letters (letterpress: lift 28px, scale 1.35→1, blur 8→0, letters 1.8f apart); the rule
// grows with 190px extension lines; a letter-spacing breath; deterministic particles (<30);
// a sign-off hold ≥30f; no caption.
// Adapted to the music and the product: each element lands on one of the building kicks
// (beats 79–83), the logo lands exactly on the drop (beat 84, the film's one whole-frame hit:
// a 1.2% scale pump), the tagline lands on the strongest kick (beat 88). The demo's warm gold
// dust and warm stage light become faint ink specks and cool white light (the product's
// palette); the closing fade goes to the product ink.
import { AbsoluteFill, Easing, Img, interpolate, staticFile, useCurrentFrame } from 'remotion';
import { beatF, BIG_KICK_BEAT, DROP_BEAT } from '../beat';
import layout from '../live-layout.json';
import { Logo } from '../lib/Logo';
import { PageCam } from '../lib/PageCam';
import { EASE, SpeedBlur, ramp, velocity } from '../lib/polish';
import { SHOTS } from '../timeline';
import { C, SANS, SERIF } from '../lib/tokens';

const START = SHOTS.finale.from;
const local = (beat: number) => beatF(beat) - START;
const DROP = local(DROP_BEAT);
const KICK = local(BIG_KICK_BEAT);
const FLY_EASE = Easing.bezier(0.34, 1.4, 0.44, 1);
const clamp = { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' } as const;
const WORD = 'Outreach desk';

type Crop = { tex: string; pageH: number; box: { x: number; y: number; w: number; h: number } };
type El = { key: string; src?: string; crop?: Crop; w: number; h: number; cx: number; cy: number; scale: number; rot: number; dx: number; dy: number; land: number; card?: boolean; radius: number };
const lay = layout;
// One element per feature shown, in two bands around the wordmark (which keeps y 400–720), each
// landing on one of the building kicks (beats 79–83; the last beat lands a pair, left and right).
const IRIS = lay.add.after.people[0];
const ASK = { x: 436, y: 921, w: 570, h: 88 }; // the humble ask's lines in Maya's real letter
export const ELS: El[] = [
  { key: 'route', src: 'run-route.png', w: lay.run.route.w, h: lay.run.route.h, cx: 960, cy: 92, scale: 0.56, rot: 0, dx: 0, dy: -240, land: local(79), radius: 10 },
  { key: 'added', crop: { tex: 'add-after.jpg', pageH: 1080, box: IRIS }, w: IRIS.w, h: IRIS.h, cx: 300, cy: 262, scale: 1.0, rot: -4, dx: -480, dy: 0, land: local(80), radius: 6 },
  { key: 'note', src: 'maya-note2.png', w: lay.maya.noteCutout.w, h: lay.maya.noteCutout.h, cx: 1560, cy: 262, scale: 1.12, rot: 3.5, dx: 480, dy: 40, land: local(81), radius: 10 },
  { key: 'ask', crop: { tex: 'maya.jpg', pageH: lay.maya.pageH, box: ASK }, w: ASK.w, h: ASK.h, cx: 930, cy: 250, scale: 1.02, rot: -1.5, dx: 0, dy: -300, land: local(82), radius: 6 },
  { key: 'held', src: 'helen-held.png', w: lay.helen.held.w, h: lay.helen.held.h, cx: 470, cy: 872, scale: 0.92, rot: -3, dx: -420, dy: 280, land: local(83), radius: 8 },
  { key: 'postmark', src: 'maya-postmark.png', w: lay.maya.postmark.w, h: lay.maya.postmark.h, cx: 1470, cy: 868, scale: 1.05, rot: -2, dx: 420, dy: 260, land: local(83), card: true, radius: 12 },
];

const SPECKS = Array.from({ length: 18 }, (_, i) => ({
  x: (i * 439 + 137) % 1920,
  y0: (i * 613 + 271) % 1080,
  rise: 0.3 + (i % 5) * 0.11,
  sway: 8 + (i % 4) * 5,
  freq: 0.022 + (i % 3) * 0.008,
  phase: (i * 0.83) % (Math.PI * 2),
  size: 2 + (i % 3) * 0.8,
  opacity: 0.12 + ((i * 7) % 5) * 0.04,
}));

export const Finale: React.FC = () => {
  const frame = useCurrentFrame();
  const duration = SHOTS.finale.duration;

  const blur = interpolate(frame, [0, 24], [0, 14], { ...clamp, easing: Easing.bezier(0.4, 0, 0.4, 1) });
  const craneT = interpolate(frame, [0, 40], [0, 1], { ...clamp, easing: Easing.bezier(0.3, 0, 0.2, 1) });
  const pushT = ramp(frame, 36, duration - 36, EASE.smooth);
  const pump = interpolate(frame, [DROP, DROP + 2, DROP + 8], [0, 1, 0], clamp);
  const camScale = (1.06 - 0.06 * craneT + 0.035 * pushT) * (1 + 0.012 * pump);
  const camTilt = 4 * (1 - craneT);
  const recede = interpolate(frame, [DROP - 8, DROP], [0, 1], clamp);
  const sweepX = interpolate(frame, [2, 14], [-700, 2020], { ...clamp, easing: Easing.bezier(0.4, 0, 0.6, 1) });
  const sweepOp = interpolate(frame, [2, 5, 11, 14], [0, 0.18, 0.18, 0], clamp);
  const stage = interpolate(frame, [DROP - 8, DROP, DROP + 8], [0, 0.6, 0.38], clamp);
  const rule = interpolate(frame, [DROP + 16, DROP + 28], [0, 1], { ...clamp, easing: Easing.bezier(0.3, 0, 0.2, 1) });
  const ruleExt = interpolate(frame, [DROP + 16, DROP + 24], [0, 1], { ...clamp, easing: Easing.bezier(0.3, 0, 0.2, 1) });
  const ruleExtFade = interpolate(frame, [DROP + 24, DROP + 30], [1, 0], clamp);
  const spacing = interpolate(frame, [DROP + 20, DROP + 24], [-0.01, 0.005], { ...clamp, easing: Easing.bezier(0.3, 0, 0.2, 1) });
  const tag = ramp(frame, KICK - 12, 12, EASE.out);
  const repo = ramp(frame, KICK - 6, 12, EASE.out);
  const fadeOut = 1 - ramp(frame, duration - 12, 11, EASE.exit);

  return (
    <AbsoluteFill style={{ background: C.ink }}>
      <AbsoluteFill style={{ opacity: fadeOut }}>
        <AbsoluteFill style={{ transform: `perspective(1400px) rotateX(${camTilt}deg) scale(${camScale})`, transformOrigin: '50% 45%' }}>
          <AbsoluteFill style={{ filter: `blur(${blur.toFixed(2)}px)` }}>
            <PageCam src="textures/live/maya.jpg" pageH={lay.maya.pageH} cam={{ cx: 960, cy: 820, zoom: 0.78 }} />
          </AbsoluteFill>
          <AbsoluteFill style={{ background: 'radial-gradient(1200px 800px at 50% 46%, rgba(233,237,243,0.86), rgba(233,237,243,0.62) 60%, rgba(233,237,243,0.42))' }} />
          {ELS.map((el) => {
            const cue = el.land - 12;
            if (frame < cue) return null;
            const posAt = (fr: number) => {
              const tt = interpolate(fr, [cue, el.land], [0, 1], { ...clamp, easing: FLY_EASE });
              return [el.dx * (1 - tt), el.dy * (1 - tt)];
            };
            const t = interpolate(frame, [cue, el.land], [0, 1], { ...clamp, easing: FLY_EASE });
            const [x, y] = posAt(frame);
            const vx = velocity((fr) => posAt(fr)[0], frame);
            const vy = velocity((fr) => posAt(fr)[1], frame);
            const press = interpolate(frame, [el.land - 3, el.land, el.land + 4], [0, 1, 0], clamp);
            const air = Math.max(0, 1 - t);
            const op = interpolate(frame, [cue, cue + 3], [0, 1], clamp) * (1 - 0.3 * recede);
            const shadowCss = `0 ${(10 + 26 * air - 5 * press).toFixed(1)}px ${(24 + 46 * air - 12 * press).toFixed(1)}px rgba(26,33,71,${(0.16 + 0.1 * air + 0.06 * press).toFixed(3)}), 0 2px 6px rgba(26,33,71,0.08)`;
            return (
              <SpeedBlur key={el.key} vx={vx} vy={vy} amount={0.3} max={22}>
                <div
                  style={{
                    position: 'absolute', left: el.cx - el.w / 2, top: el.cy - el.h / 2, width: el.w, height: el.h,
                    transform: `translate(${x.toFixed(2)}px, ${y.toFixed(2)}px) rotate(${(el.rot * (2 - t)).toFixed(3)}deg) scale(${(el.scale * (1.12 - 0.12 * t) * (1 - 0.015 * press)).toFixed(4)})`,
                    opacity: op, filter: `saturate(${1 - 0.08 * recede}) blur(${(1.1 * recede).toFixed(2)}px)`,
                  }}
                >
                  {el.card ? (
                    <div style={{ position: 'absolute', inset: -12, borderRadius: el.radius, background: '#ffffff', boxShadow: shadowCss }} />
                  ) : null}
                  {el.crop ? (
                    <div
                      style={{
                        position: 'absolute', inset: 0, borderRadius: el.radius, boxShadow: shadowCss,
                        backgroundImage: `url(${staticFile(`textures/live/${el.crop.tex}`)})`,
                        backgroundSize: `1920px ${el.crop.pageH}px`,
                        backgroundPosition: `-${el.crop.box.x}px -${el.crop.box.y}px`,
                      }}
                    />
                  ) : (
                    <Img src={staticFile(`textures/live/${el.src}`)} style={{ position: 'absolute', inset: 0, width: el.w, height: el.h, borderRadius: el.radius, boxShadow: el.card ? undefined : shadowCss }} />
                  )}
                </div>
              </SpeedBlur>
            );
          })}
        </AbsoluteFill>

        <AbsoluteFill style={{ pointerEvents: 'none' }}>
          {SPECKS.map((d, i) => {
            const y = (((d.y0 - frame * d.rise) % 1080) + 1080) % 1080;
            const x = d.x + Math.sin(frame * d.freq + d.phase) * d.sway;
            return <div key={i} style={{ position: 'absolute', left: x, top: y, width: d.size, height: d.size, borderRadius: '50%', background: C.ink, opacity: d.opacity * (0.7 + 0.3 * Math.sin(frame * 0.21 + d.phase * 3)) }} />;
          })}
        </AbsoluteFill>

        {sweepOp > 0 && (
          <AbsoluteFill style={{ mixBlendMode: 'overlay' }}>
            <div style={{ position: 'absolute', top: 0, bottom: 0, left: sweepX - 300, width: 600, background: 'linear-gradient(90deg, rgba(255,255,255,0), rgba(255,255,255,1) 50%, rgba(255,255,255,0))', opacity: sweepOp }} />
          </AbsoluteFill>
        )}
        {stage > 0 && <AbsoluteFill style={{ background: 'radial-gradient(760px 380px at 960px 470px, rgba(255,255,255,0.96), rgba(255,255,255,0.4) 55%, rgba(255,255,255,0) 76%)', opacity: stage }} />}

        <AbsoluteFill style={{ justifyContent: 'center', alignItems: 'center' }}>
          <div style={{ textAlign: 'center', transform: `scale(${1 + 0.012 * pump})`, marginTop: 40 }}>
            <div style={{ fontFamily: SERIF, fontSize: 118, fontWeight: 700, lineHeight: 1.18, color: C.ink, letterSpacing: `${(-0.01 + spacing).toFixed(4)}em`, display: 'flex', alignItems: 'center', justifyContent: 'center', textShadow: '0 1px 0 rgba(255,255,255,0.8), 0 14px 36px rgba(26,33,71,0.14)' }}>
              {(() => {
                const t = interpolate(frame, [DROP - 8, DROP], [0, 1], { ...clamp, easing: Easing.bezier(0.2, 0.75, 0.3, 1) });
                return (
                  <div style={{ marginRight: 34, opacity: t, transform: `translateY(${(1 - t) * 28}px) scale(${1.35 - 0.35 * t})`, filter: t < 0.995 ? `blur(${((1 - t) * 8).toFixed(2)}px)` : undefined }}>
                    <Logo size={150} />
                  </div>
                );
              })()}
              {WORD.split('').map((ch, i) => {
                const delay = Math.round(DROP - 4 + i * 1.8);
                const t = interpolate(frame, [delay, delay + 8], [0, 1], { ...clamp, easing: Easing.bezier(0.2, 0.75, 0.3, 1) });
                return (
                  <span key={i} style={{ opacity: t, transform: `translateY(${(1 - t) * 28}px) scale(${1.35 - 0.35 * t})`, filter: `blur(${((1 - t) * 8).toFixed(2)}px)`, display: 'inline-block', whiteSpace: 'pre' }}>
                    {ch}
                  </span>
                );
              })}
            </div>
            <div style={{ position: 'relative', height: 6, width: 260, margin: '30px auto 0' }}>
              <div style={{ position: 'absolute', inset: 0, borderRadius: 3, background: C.ink, transform: `scaleX(${rule})` }} />
              {ruleExt > 0 && ruleExtFade > 0 && (
                <>
                  <div style={{ position: 'absolute', top: 2.5, height: 1, right: '100%', width: 190 * ruleExt, background: C.ink, opacity: ruleExtFade }} />
                  <div style={{ position: 'absolute', top: 2.5, height: 1, left: '100%', width: 190 * ruleExt, background: C.ink, opacity: ruleExtFade }} />
                </>
              )}
            </div>
            <div style={{ fontFamily: SERIF, fontSize: 54, color: C.ink, marginTop: 34, opacity: tag, transform: `translateY(${((1 - tag) * 8).toFixed(2)}px)` }}>
              Write to the right people. Humbly, with a source for every claim.
            </div>
            <div style={{ fontFamily: SANS, fontSize: 40, fontWeight: 500, color: C.soft, marginTop: 22, opacity: repo, transform: `translateY(${((1 - repo) * 8).toFixed(2)}px)` }}>
              github.com/ZelinZhu-Richard/Distributed-Research-Email-Agent
            </div>
          </div>
        </AbsoluteFill>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
