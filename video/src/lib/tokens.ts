// The product's own tokens (src/web/static/app.css). The film adds nothing outside them.
import { bezier } from './polish';

export const C = {
  desk: '#e9edf3',
  sheet: '#ffffff',
  ink: '#1a2147',
  soft: '#535b7c',
  rule: '#cbd2df',
  marker: '#ffec8c',
  lit: '#ffdb4d',
  pencil: '#b4232a',
  stamp: '#1d6a50',
};

export const SERIF = 'Charter, "Bitstream Charter", "Iowan Old Style", Georgia, serif';
export const SANS = '"Avenir Next", Avenir, "Helvetica Neue", sans-serif';

/** Motion personality (DESIGN.md §2): calm and trustworthy; only physical landings overshoot. */
export const M = {
  enter: bezier(0, 0, 0.2, 1),
  land: bezier(0.34, 1.4, 0.44, 1),
  camera: bezier(0.55, 0, 0.18, 1),
};

export const shadow = (elevation: number) =>
  `0 ${(1 + elevation * 0.06).toFixed(1)}px ${(2 + elevation * 0.2).toFixed(1)}px rgba(26,33,71,${(0.14 / (1 + elevation / 24)).toFixed(3)}), ` +
  `0 ${(elevation * 0.55).toFixed(1)}px ${(elevation * 1.3).toFixed(1)}px ${(-elevation * 0.22).toFixed(1)}px rgba(26,33,71,${(0.1 + (Math.min(elevation, 64) / 64) * 0.24).toFixed(3)})`;
