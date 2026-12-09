// Workbench manifest (video-shotcraft references/workbench.md §2–3): how the film decomposes into
// editable clips. Every table is imported from the timeline the film renders from (SHOTS,
// TITLE_CARDS, CAPTIONS, SFX), so there is no second copy of the timing. Copy is editable in the
// inspector (title cards, captions); motion timing (cues, eases, camera paths) is not exposed.
import { createElement, type FC } from 'react';
import { BGM_FILE, BGM_VOLUME } from './beat';
import { Caption } from './lib/Caption';
import { Main } from './Main';
import { AddPerson } from './shots/AddPerson';
import { BrandOpen } from './shots/BrandOpen';
import { CheckedSaved } from './shots/CheckedSaved';
import { FactCheck } from './shots/FactCheck';
import { Finale } from './shots/Finale';
import { HeroLetter } from './shots/HeroLetter';
import { RouteRun } from './shots/RouteRun';
import { SoftAsk } from './shots/SoftAsk';
import { TitleCard } from './shots/TitleCard';
import { SFX } from './sfx';
import { CAPTIONS, SHOTS, TITLE_CARDS, TOTAL } from './timeline';

type Field = Record<string, unknown> & { type: string; key: string; label: string; default: unknown };
const textarea = (key: string, label: string, def: string): Field => ({ type: 'textarea', key, label, default: def });

export const TitleCardUnit: FC<{ text?: string; duration?: number }> = ({ text = '', duration = 59 }) =>
  createElement(TitleCard, { text, duration });
TitleCardUnit.displayName = 'TitleCard';

export const CaptionUnit: FC<{ text?: string; duration?: number }> = ({ text = '', duration = 60 }) =>
  createElement(Caption, { text, duration });
CaptionUnit.displayName = 'Caption';

const scene = (id: keyof typeof SHOTS, label: string, component: FC) => ({
  id,
  label,
  from: SHOTS[id].from,
  duration: SHOTS[id].duration,
  component,
});

const title = (id: keyof typeof TITLE_CARDS, label: string) => ({
  ...scene(id, label, TitleCardUnit),
  props: { text: TITLE_CARDS[id] },
  schema: [textarea('text', 'Copy (*word* = italic accent, " / " = line break)', '')],
  durationProp: 'duration',
  cardId: 'title-card',
  cardName: 'Title card',
});

export const WORKBENCH = {
  name: 'Outreach desk · promo',
  fps: 30,
  width: 1920,
  height: 1080,
  total: TOTAL,
  background: '#e9edf3',
  shots: [
    scene('open', 'S1 Brand open (brand-ink-open)', BrandOpen),
    scene('hero', 'S2 Claims and sources (cursor-flyover)', HeroLetter),
    title('title1', 'Title 1'),
    scene('add', 'S4 Add a person (type-and-filter)', AddPerson),
    scene('route', 'S5 Route during a run (timeline-travel)', RouteRun),
    title('title2', 'Title 2'),
    scene('check', 'S7 Fact-check (draw-svg-trace)', FactCheck),
    scene('soft', 'S8 Asks softly (typewriter error-retype)', SoftAsk),
    title('title3', 'Title 3'),
    scene('saved', 'S10 Checked, then saved (row-embed)', CheckedSaved),
    scene('finale', 'S11 Finale (outro-group-photo-launch)', Finale),
  ],
  captions: CAPTIONS.map((c, i) => ({
    id: `caption-${i + 1}`,
    label: `Caption: ${c.text}`,
    from: SHOTS[c.shot].from + c.at,
    duration: c.until - c.at,
    component: CaptionUnit,
    props: { text: c.text },
    schema: [textarea('text', 'Caption', '')],
    durationProp: 'duration',
    cardId: 'caption',
    cardName: 'Caption',
  })),
  sfx: SFX.map((s) => ({ from: s.from, duration: s.durationInFrames ?? 90, src: s.src, volume: s.volume, label: s.label })),
  // The workbench plays the music at one constant volume; the film adds 18f/36f fades and the
  // ducks in sfx.ts (MUSIC_DUCKS). Parity compares pictures, so it is unaffected.
  bgm: [{ from: 0, duration: TOTAL, src: BGM_FILE, volume: BGM_VOLUME, label: 'House Vibez (Mixkit), from 21.7s' }],
  order: ['captions'],
  original: Main,
};
