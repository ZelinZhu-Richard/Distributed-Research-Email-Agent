// Narrative caption. Adapted from video-shotcraft assets/lib/Caption.tsx, raised to 58px (Q11)
// and set in the product's caption style from the styleframe: Avenir Next 600 on a white card.
import { interpolate, useCurrentFrame } from 'remotion';
import { C, SANS, shadow } from './tokens';

export const Caption: React.FC<{ text: string; duration: number; align?: 'left' | 'center' }> = ({ text, duration, align = 'left' }) => {
  const frame = useCurrentFrame();
  const inT = interpolate(frame, [0, 10], [0, 1], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });
  const outT = interpolate(frame, [duration - 8, duration], [1, 0], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });
  return (
    <div
      style={{
        position: 'absolute',
        left: align === 'left' ? 96 : 0,
        right: align === 'left' ? undefined : 0,
        bottom: 84,
        display: 'flex',
        justifyContent: align === 'left' ? 'flex-start' : 'center',
        opacity: inT * outT,
        transform: `translateY(${((1 - inT) * 14).toFixed(2)}px)`,
        pointerEvents: 'none',
      }}
    >
      <div
        style={{
          padding: '22px 36px 24px',
          borderRadius: 16,
          background: 'rgba(255,255,255,0.95)',
          boxShadow: shadow(18),
          fontFamily: SANS,
          fontWeight: 600,
          fontSize: 58,
          letterSpacing: '-0.01em',
          color: C.ink,
          whiteSpace: 'nowrap',
        }}
      >
        {text}
      </div>
    </div>
  );
};
