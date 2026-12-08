import { AbsoluteFill } from 'remotion';
import { Desk } from '../lib/Desk';
import { C, SANS } from '../lib/tokens';

export const Placeholder: React.FC<{ name: string }> = ({ name }) => (
  <AbsoluteFill>
    <Desk />
    <AbsoluteFill style={{ display: 'grid', placeItems: 'center', fontFamily: SANS, fontSize: 60, color: C.soft }}>{name}</AbsoluteFill>
  </AbsoluteFill>
);
