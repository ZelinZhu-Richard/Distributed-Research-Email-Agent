// Beat grid for "House Vibez" (Mixkit, Lily J), from analysis/house-vibez/beat_data.json.
// Times are float seconds until the last step (music-beat-sync §4).

export const FPS = 30;
export const BPM = 122.0003;
/**
 * Track time where the film's music starts, as whole frames: a bar line, 28 beats after t0.
 * public/audio/bgm/house-vibez-film.wav is the track already cut here (lossless, so no encoder
 * delay), and both the film and the motion workbench play that file from its start.
 */
export const MUSIC_TRIM_BEFORE = 651;
export const BGM_FILE = 'audio/bgm/house-vibez-film.wav';
export const BGM_VOLUME = 0.42;
/** Film time of film-beat 0 (analysis t0 + 28·T − trim). Never edited by hand. */
export const SOURCE_BEAT0 = -0.00075;
export const BEAT_INT = 0.491802;
/**
 * Measured after rendering (§5b, sound-design §4.6), 2026-12-08: the music and every sharp SFX
 * are heard 2048 samples (1.28f) after their frame (AAC encoder priming). Pipeline: Remotion
 * 4.0.484, H.264 + AAC, 48 kHz, MP4. Probes: the route thump and the drop impact (normalized
 * cross-correlation 1.00 / 0.90, both +1.28f); the music's own beats (+36 ms). See DESIGN.md.
 */
export const OUTPUT_AUDIO_OFFSET_SEC = 2048 / 48000;

export const beatT = (n: number) => SOURCE_BEAT0 + OUTPUT_AUDIO_OFFSET_SEC + n * BEAT_INT;
export const beatF = (n: number) => Math.round(beatT(n) * FPS);

/** Film beats with a musical role (see DESIGN.md §1). */
export const DROP_BEAT = 84;
export const BIG_KICK_BEAT = 88;
export const END_BEAT = 92;
