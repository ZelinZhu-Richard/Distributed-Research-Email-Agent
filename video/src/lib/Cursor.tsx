// From video-shotcraft demos/camera/cursor-flyover (Cursor + ripple), recoloured to the product ink.
import { C } from './tokens';
import { EASE } from './polish';

export const Cursor: React.FC<{ x: number; y: number; press?: number; opacity?: number }> = ({ x, y, press = 0, opacity = 1 }) => (
  <div style={{ position: 'absolute', left: x, top: y, opacity }}>
    <svg
      viewBox="0 0 24 24"
      width={44}
      height={44}
      style={{
        position: 'absolute',
        left: -3,
        top: -2,
        overflow: 'visible',
        filter: 'drop-shadow(0 2px 2px rgba(26,33,71,0.35)) drop-shadow(0 8px 12px rgba(26,33,71,0.25))',
        transform: `scale(${(1 - 0.16 * press).toFixed(3)})`,
        transformOrigin: '3px 2px',
      }}
    >
      <path d="M4.5 2.5 L4.5 19.2 L8.9 15 L11.9 21.6 L14.9 20.3 L11.9 13.8 L18.2 13.4 Z" fill={C.ink} stroke="#ffffff" strokeWidth={1.6} strokeLinejoin="round" />
    </svg>
  </div>
);

/** 80px ring ripple over 18f (cursor-flyover). p = 0..1. */
export const Ripple: React.FC<{ x: number; y: number; p: number }> = ({ x, y, p }) =>
  p < 0 || p >= 1 ? null : (
    <div
      style={{
        position: 'absolute',
        left: x - 40,
        top: y - 40,
        width: 80,
        height: 80,
        borderRadius: 40,
        border: `3px solid rgba(26,33,71,${((1 - p) * 0.8).toFixed(3)})`,
        background: `rgba(26,33,71,${((1 - p) * 0.08).toFixed(3)})`,
        transform: `scale(${(0.3 + EASE.out(p) * 1.2).toFixed(3)})`,
      }}
    />
  );
