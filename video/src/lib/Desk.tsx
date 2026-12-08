import { AbsoluteFill, Img, staticFile } from 'remotion';
import { C } from './tokens';

/** The dashboard's linen desk, rendered from its own Canvas UI effect. */
export const Desk: React.FC<{ paper?: boolean }> = ({ paper = false }) => (
  <AbsoluteFill style={{ background: paper ? C.sheet : C.desk }}>
    <Img
      src={staticFile(`textures/${paper ? 'paper' : 'linen'}.jpg`)}
      style={{ width: 1920, height: 1080, objectFit: 'cover' }}
    />
  </AbsoluteFill>
);
