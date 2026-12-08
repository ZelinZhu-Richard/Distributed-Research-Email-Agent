// Beat grid for "House Vibez" (Mixkit, Lily J), from analysis/house-vibez/beat_data.json.
// Times are float seconds until the last step (music-beat-sync §4).

export const FPS = 30;
export const BPM = 122.0003;
/** Track time where the film's music starts, as whole frames: a bar line, 28 beats after t0. */
export const MUSIC_TRIM_BEFORE = 651;
/** Film time of film-beat 0 (analysis t0 + 28·T − trim). Never edited by hand. */
export const SOURCE_BEAT0 = -0.00075;
export const BEAT_INT = 0.491802;
/** Measured after rendering (§5b); stays 0 until a measurement says otherwise. */
export const OUTPUT_AUDIO_OFFSET_SEC = 0;

export const beatT = (n: number) => SOURCE_BEAT0 + OUTPUT_AUDIO_OFFSET_SEC + n * BEAT_INT;
export const beatF = (n: number) => Math.round(beatT(n) * FPS);

/** Film beats with a musical role (see DESIGN.md §1). */
export const DROP_BEAT = 84;
export const BIG_KICK_BEAT = 88;
export const END_BEAT = 92;
