export const WIDTH = 1080;
export const HEIGHT = 1920;
export const FPS = 30;

// Vertical safe zones: platform UI (likes, captions, handles) covers the bottom
// ~380px and the right ~140px, so content stays inside this box.
export const SAFE = { top: 150, bottom: 380, left: 72, right: 140 };
export const CAPTION_TOP = 1330;

export const colors = {
  bg: "#0B0F17",
  panel: "#121826",
  panelBorder: "#1F2A3D",
  grid: "rgba(148,163,184,0.07)",
  text: "#E6EDF7",
  muted: "#8B98AE",
  accentDefault: "#38BDF8",
  good: "#34D399",
  bad: "#F87171",
  warn: "#FBBF24",
};

export const fonts = {
  sans: "Inter, 'Helvetica Neue', Arial, sans-serif",
  mono: "'JetBrains Mono', 'Fira Code', Menlo, monospace",
};

export const SCENE_PAD_SEC = 0.35; // breathing room after each narration
export const WORDS_PER_SEC = 2.6; // estimate when no audio is attached
