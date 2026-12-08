// From video-shotcraft assets/lib/DigitRoll.tsx: odometer roll, 22f per digit, 4f apart.
// Recoloured to ink and set in the product's serif numerals.
import { interpolate, useCurrentFrame, Easing } from 'remotion';
import { C, SERIF } from './tokens';

const DIGITS = '0123456789';

export const DigitRoll: React.FC<{ value: string; delay?: number; fontSize?: number; color?: string; frame?: number }> = ({
  value,
  delay = 0,
  fontSize = 30,
  color = C.ink,
  frame: frameProp,
}) => {
  const own = useCurrentFrame();
  const frame = frameProp ?? own;
  const lineH = fontSize * 1.15;
  return (
    <span style={{ display: 'inline-flex', overflow: 'hidden', height: lineH, verticalAlign: 'bottom', fontFamily: SERIF }}>
      {value.split('').map((ch, i) => {
        const target = DIGITS.indexOf(ch);
        if (target < 0) return <span key={i} style={{ fontSize, lineHeight: `${lineH}px`, color }}>{ch}</span>;
        const t = interpolate(frame, [delay + i * 4, delay + i * 4 + 22], [0, 1], {
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
          easing: Easing.bezier(0.25, 0.8, 0.25, 1),
        });
        const offset = (10 + target) * t * lineH;
        return (
          <span key={i} style={{ display: 'inline-block', height: lineH }}>
            <span style={{ display: 'block', transform: `translateY(${-offset}px)` }}>
              {(DIGITS + DIGITS).split('').map((d, j) => (
                <span key={j} style={{ display: 'block', fontSize, lineHeight: `${lineH}px`, color, fontVariantNumeric: 'tabular-nums lining-nums' }}>
                  {d}
                </span>
              ))}
            </span>
          </span>
        );
      })}
    </span>
  );
};
