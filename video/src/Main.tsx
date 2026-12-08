import { AbsoluteFill, Audio, Sequence, interpolate, staticFile } from 'remotion';
import { MUSIC_TRIM_BEFORE } from './beat';
import { Caption } from './lib/Caption';
import { SFX } from './sfx';
import { CAPTIONS, SHOTS, TITLE_CARDS, TOTAL, type ShotId } from './timeline';
import { AddPerson } from './shots/AddPerson';
import { BrandOpen } from './shots/BrandOpen';
import { CheckedSaved } from './shots/CheckedSaved';
import { FactCheck } from './shots/FactCheck';
import { Finale } from './shots/Finale';
import { HeroLetter } from './shots/HeroLetter';
import { Placeholder } from './shots/Placeholder';
import { RouteRun } from './shots/RouteRun';
import { SoftAsk } from './shots/SoftAsk';
import { TitleCard } from './shots/TitleCard';

const title = (id: keyof typeof TITLE_CARDS): React.FC => {
  const Card: React.FC = () => <TitleCard text={TITLE_CARDS[id]} duration={SHOTS[id].duration} />;
  return Card;
};

const SCENES: Partial<Record<ShotId, React.FC>> = {
  open: BrandOpen,
  hero: HeroLetter,
  title1: title('title1'),
  add: AddPerson,
  route: RouteRun,
  title2: title('title2'),
  check: FactCheck,
  soft: SoftAsk,
  title3: title('title3'),
  saved: CheckedSaved,
  finale: Finale,
};

export const Main: React.FC<{ bgm: boolean }> = ({ bgm }) => (
  <AbsoluteFill style={{ background: '#e9edf3' }}>
    {(Object.keys(SHOTS) as ShotId[]).map((id) => {
      const s = SHOTS[id];
      const Scene = SCENES[id];
      return (
        <Sequence key={id} name={id} from={s.from} durationInFrames={s.duration}>
          {Scene ? <Scene /> : <Placeholder name={id} />}
        </Sequence>
      );
    })}
    {CAPTIONS.map((c) => (
      <Sequence key={c.text} name={`caption: ${c.text}`} from={SHOTS[c.shot].from + c.at} durationInFrames={c.until - c.at}>
        <Caption text={c.text} duration={c.until - c.at} />
      </Sequence>
    ))}
    {SFX.map((s, i) => (
      <Sequence key={`sfx-${i}`} name={`sfx: ${s.label}`} from={s.from} durationInFrames={s.durationInFrames ?? 90}>
        <Audio src={staticFile(s.src)} volume={s.volume} />
      </Sequence>
    ))}
    {bgm ? (
      <Audio
        src={staticFile('audio/bgm/house-vibez.mp3')}
        trimBefore={MUSIC_TRIM_BEFORE}
        volume={(f) =>
          0.42 *
          interpolate(f, [0, 18], [0, 1], { extrapolateRight: 'clamp' }) *
          interpolate(f, [TOTAL - 36, TOTAL], [1, 0], { extrapolateLeft: 'clamp' })
        }
      />
    ) : null}
  </AbsoluteFill>
);
