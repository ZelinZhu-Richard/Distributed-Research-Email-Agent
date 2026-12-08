import { C } from './tokens';

/** The product logo (src/web/static/index.html): a letter with a highlighter stroke. */
export const Logo: React.FC<{ size: number; stroke?: number; ink?: number }> = ({ size, stroke = 1, ink = 1 }) => (
  <svg viewBox="0 0 32 32" width={size} height={size} style={{ overflow: 'visible' }}>
    <path d="M2.5 21.2 L28.6 18.4 L29.5 26.2 L3.4 29 Z" fill={C.lit} style={{ clipPath: `inset(0 ${((1 - stroke) * 100).toFixed(2)}% 0 0)` }} />
    <rect x="4.5" y="6.5" width="23" height="17" rx="2.5" fill="none" stroke={C.ink} strokeWidth={2.4} pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - ink} />
    <path d="M5.8 8.2 L16 16 L26.2 8.2" fill="none" stroke={C.ink} strokeWidth={2.4} strokeLinecap="round" strokeLinejoin="round" pathLength={1} strokeDasharray="1 1" strokeDashoffset={Math.min(1, Math.max(0, 1 - (ink - 0.4) / 0.6))} />
  </svg>
);
