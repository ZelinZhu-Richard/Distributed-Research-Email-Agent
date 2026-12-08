// Breathers between features. Card: paper-title-card (demos/typography/paper-title-card).
// Kept from the demo: word i presses in at 4 + 4i over 9f on bezier(0.2,0.75,0.3,1), scale
// 1.28→1, blur 7px→0, opacity; the closing underline scaleX 0→1 over 16–34f; 8f fade out.
// Re-skinned to the product: its own paper texture, Charter in ink, the one accent word in
// italic ink (amber is banned and yellow is reserved for claims), left-aligned like the
// styleframe, with the logo and wordmark as a quiet footer.
import React from 'react';
import { AbsoluteFill, Easing, interpolate, useCurrentFrame } from 'remotion';
import { Desk } from '../lib/Desk';
import { Logo } from '../lib/Logo';
import { C, SERIF } from '../lib/tokens';

/** "*word*" is the accent word; " / " forces a line break. */
const parse = (text: string) =>
  text.split(' / ').flatMap((line, li, lines) =>
    line.split(' ').map((w, wi, ws) => ({
      text: w.replace(/\*/g, ''),
      accent: w.startsWith('*'),
      br: li < lines.length - 1 && wi === ws.length - 1,
    })),
  );

export const TitleCard: React.FC<{ text: string; duration: number }> = ({ text, duration }) => {
  const frame = useCurrentFrame();
  const words = parse(text);
  const fadeOut = interpolate(frame, [duration - 8, duration], [1, 0], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });
  const underline = interpolate(frame, [16, 34], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: Easing.bezier(0.3, 0, 0.2, 1),
  });
  return (
    <AbsoluteFill>
      <Desk paper />
      <AbsoluteFill style={{ opacity: fadeOut }}>
        <div style={{ position: 'absolute', left: 220, top: 0, bottom: 0, display: 'flex', flexDirection: 'column', justifyContent: 'center' }}>
          <div
            style={{
              fontFamily: SERIF,
              fontSize: 116,
              fontWeight: 700,
              lineHeight: 1.1,
              letterSpacing: '-0.02em',
              color: C.ink,
              display: 'flex',
              flexWrap: 'wrap',
              columnGap: '0.26em',
              maxWidth: 1480,
            }}
          >
            {words.map((w, i) => {
              const delay = 4 + i * 4;
              const t = interpolate(frame, [delay, delay + 9], [0, 1], {
                extrapolateLeft: 'clamp',
                extrapolateRight: 'clamp',
                easing: Easing.bezier(0.2, 0.75, 0.3, 1),
              });
              return (
                <React.Fragment key={i}>
                  <span
                    style={{
                      display: 'inline-block',
                      opacity: t,
                      transform: `scale(${1.28 - 0.28 * t})`,
                      transformOrigin: '0% 70%',
                      filter: `blur(${((1 - t) * 7).toFixed(2)}px)`,
                      fontStyle: w.accent ? 'italic' : 'normal',
                      fontWeight: w.accent ? 400 : 700,
                    }}
                  >
                    {w.text}
                  </span>
                  {w.br && <span style={{ flexBasis: '100%', height: 0 }} />}
                </React.Fragment>
              );
            })}
          </div>
          <div style={{ height: 6, width: 220, marginTop: 44, borderRadius: 3, background: C.ink, transform: `scaleX(${underline})`, transformOrigin: '0 50%' }} />
        </div>
        <div style={{ position: 'absolute', left: 220, bottom: 110, display: 'flex', alignItems: 'center', gap: 18, fontFamily: SERIF, fontSize: 40, fontWeight: 700, color: C.ink }}>
          <Logo size={52} />
          Outreach desk
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
