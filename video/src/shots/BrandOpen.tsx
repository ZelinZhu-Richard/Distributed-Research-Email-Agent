// Shot 1: brand open. Card: brand-ink-open (demos/typography/brand-ink-open).
// Kept from the demo: a pen draws a mark first; glyph i presses in at delay + 3i over 12f,
// scale 1.6→1 from the bottom, blur 6px→0, with a short under-glint; a kicker types at 0.7f
// per character (decorative text only) with a blinking block cursor; the complete lockup holds
// ≥30f; the exit is faster than the entrance (7f: lift 40px, shrink 12%, fade).
// Adapted: the pen draws the product's own logo (envelope, flap, then the highlighter stroke)
// instead of the demo's crosshair; ink instead of amber; the kicker is sentence case.
import { AbsoluteFill, Easing, interpolate, useCurrentFrame } from 'remotion';
import { Desk } from '../lib/Desk';
import { Logo } from '../lib/Logo';
import { C, SANS, SERIF } from '../lib/tokens';

const WORDMARK = 'Outreach desk';
const KICKER = 'Humble, fact-checked research outreach';
const LETTER0 = 22;
const KICK0 = 50;
const PER_CHAR = 0.7;
const EXIT = 110;

const clamp = { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' } as const;

export const BrandOpen: React.FC = () => {
  const frame = useCurrentFrame();
  const ink = interpolate(frame, [0, 20], [0, 1], { ...clamp, easing: Easing.bezier(0.3, 0, 0.2, 1) });
  const stroke = interpolate(frame, [18, 28], [0, 1], { ...clamp, easing: Easing.bezier(0.4, 0, 0.2, 1) });

  const kickChars = Math.floor(Math.max(0, frame - KICK0) / PER_CHAR);
  const kickDone = KICK0 + KICKER.length * PER_CHAR;
  const cursorOn = frame >= KICK0 && frame <= 100 && (frame < kickDone || Math.floor((frame - kickDone) / 2) % 2 === 0);

  const out = interpolate(frame, [EXIT, EXIT + 7], [0, 1], { ...clamp, easing: Easing.bezier(0.4, 0, 0.5, 1) });

  return (
    <AbsoluteFill>
      <Desk paper />
      <AbsoluteFill style={{ justifyContent: 'center', alignItems: 'center' }}>
        <div style={{ textAlign: 'center', opacity: 1 - out, transform: `translateY(${-out * 40}px) scale(${1 - out * 0.12})` }}>
          <div style={{ display: 'flex', justifyContent: 'center', marginBottom: 40 }}>
            <Logo size={150} ink={ink} stroke={stroke} />
          </div>
          <div style={{ fontFamily: SERIF, fontSize: 132, fontWeight: 700, color: C.ink, letterSpacing: '-0.015em', lineHeight: 1, whiteSpace: 'pre', display: 'inline-flex', alignItems: 'flex-end' }}>
            {WORDMARK.split('').map((ch, i) => {
              const delay = LETTER0 + i * 3;
              const t = interpolate(frame, [delay, delay + 12], [0, 1], { ...clamp, easing: Easing.bezier(0.2, 0.7, 0.25, 1) });
              const glint = interpolate(frame, [delay + 8, delay + 12, delay + 16], [0, 1, 0], clamp);
              return (
                <span key={i} style={{ position: 'relative', display: 'inline-block', opacity: t, transform: `scale(${1.6 - 0.6 * t})`, transformOrigin: 'center bottom', filter: `blur(${((1 - t) * 6).toFixed(2)}px)` }}>
                  {ch}
                  <span style={{ position: 'absolute', left: '50%', bottom: -8, transform: 'translateX(-50%)', width: `${glint * 100}%`, height: 2, background: C.ink, opacity: glint * 0.8, borderRadius: 2 }} />
                </span>
              );
            })}
          </div>
          <div style={{ fontFamily: SANS, fontSize: 38, fontWeight: 500, color: C.soft, marginTop: 34, height: 46, display: 'flex', justifyContent: 'center', alignItems: 'center' }}>
            <span style={{ whiteSpace: 'pre' }}>{KICKER.slice(0, kickChars)}</span>
            <span style={{ display: 'inline-block', width: 16, height: 36, marginLeft: 4, background: C.ink, opacity: cursorOn ? 0.8 : 0 }} />
          </div>
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
