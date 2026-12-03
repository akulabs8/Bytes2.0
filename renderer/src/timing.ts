import { Caption, Scene, Storyboard } from "./types";
import { FPS, SCENE_PAD_SEC, WORDS_PER_SEC } from "./theme";

export const sceneDurationSec = (scene: Scene): number => {
  if (scene.audio?.durationSec) return scene.audio.durationSec + SCENE_PAD_SEC;
  const words = scene.narration.trim().split(/\s+/).length;
  return Math.max(2.5, words / WORDS_PER_SEC) + SCENE_PAD_SEC;
};

export const sceneFrames = (scene: Scene): number => Math.ceil(sceneDurationSec(scene) * FPS);

export const totalFrames = (sb: Storyboard): number =>
  sb.scenes.reduce((sum, s) => sum + sceneFrames(s), 0);

/** Captions for a scene; synthesised evenly from narration when none were aligned. */
export const sceneCaptions = (scene: Scene): Caption[] => {
  if (scene.captions && scene.captions.length > 0) return scene.captions;
  const words = scene.narration.trim().split(/\s+/);
  const dur = sceneDurationSec(scene) - SCENE_PAD_SEC;
  const totalChars = words.reduce((n, w) => n + w.length + 1, 0);
  let t = 0;
  return words.map((w) => {
    const d = (dur * (w.length + 1)) / totalChars;
    const c = { text: w, startSec: t, endSec: t + d };
    t += d;
    return c;
  });
};

const norm = (s: string) => s.toLowerCase().replace(/[^a-z0-9]/g, "");

/**
 * When does a cue word get spoken? Falls back to evenly spacing `count` cues
 * across the narration so animations still progress without alignment data.
 */
export const cueTimeSec = (
  scene: Scene,
  cue: string | null | undefined,
  index: number,
  count: number,
): number => {
  const caps = sceneCaptions(scene);
  if (cue) {
    const target = norm(cue);
    const hit = caps.find((c) => norm(c.text) === target) ?? caps.find((c) => norm(c.text).startsWith(target));
    if (hit) return hit.startSec;
  }
  const spoken = sceneDurationSec(scene) - SCENE_PAD_SEC;
  return (spoken * (index + 0.5)) / Math.max(1, count) - 0.3;
};
