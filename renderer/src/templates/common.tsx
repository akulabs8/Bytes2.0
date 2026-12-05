import React from "react";
import { spring, useCurrentFrame, useVideoConfig } from "remotion";
import { CAPTION_TOP, colors, SAFE } from "../theme";

/** The region a template may draw in: below the top bar, above the captions. */
export const ContentArea: React.FC<{ children: React.ReactNode; style?: React.CSSProperties }> = ({
  children,
  style,
}) => (
  <div
    style={{
      position: "absolute",
      top: SAFE.top,
      bottom: 1920 - CAPTION_TOP + 40,
      left: SAFE.left,
      right: SAFE.left + 28,
      display: "flex",
      flexDirection: "column",
      ...style,
    }}
  >
    {children}
  </div>
);

export const usePop = (delayFrames: number, damping = 14) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  return spring({ frame: frame - delayFrames, fps, config: { damping } });
};

export const Pill: React.FC<{ color: string; children: React.ReactNode; size?: number }> = ({
  color,
  children,
  size = 30,
}) => (
  <span
    style={{
      display: "inline-block",
      padding: `${size * 0.3}px ${size * 0.7}px`,
      borderRadius: 999,
      border: `2px solid ${color}`,
      background: `${color}1F`,
      color,
      fontSize: size,
      fontWeight: 700,
      letterSpacing: 2,
      textTransform: "uppercase",
    }}
  >
    {children}
  </span>
);

export const SourceBadge: React.FC<{ label: string; accent: string }> = ({ label, accent }) => (
  <div style={{ display: "flex", alignItems: "center", gap: 14, color: colors.muted, fontSize: 30 }}>
    <div style={{ width: 14, height: 14, borderRadius: 7, background: accent }} />
    <span>Source:</span>
    <span style={{ color: colors.text, fontWeight: 600 }}>{label}</span>
  </div>
);

/** Seconds since the scene started. */
export const useSceneSec = () => useCurrentFrame() / useVideoConfig().fps;

/** Index of the last cue that has fired (-1 before the first). */
export const activeIndex = (times: number[], t: number) => {
  let a = -1;
  times.forEach((x, i) => {
    if (t >= x) a = i;
  });
  return a;
};

/** 0..1 ramp that starts at `at` seconds and lasts `dur`. */
export const ramp = (t: number, at: number, dur = 0.35) => Math.max(0, Math.min(1, (t - at) / dur));

export const Card: React.FC<{
  children: React.ReactNode;
  lit?: number;
  accent: string;
  style?: React.CSSProperties;
}> = ({ children, lit = 0, accent, style }) => (
  <div
    style={{
      background: colors.panel,
      border: `3px solid ${lit > 0.02 ? accent : colors.panelBorder}`,
      borderRadius: 24,
      boxShadow: lit > 0.02 ? `0 0 ${44 * lit}px ${accent}66` : "0 16px 40px rgba(0,0,0,0.4)",
      ...style,
    }}
  >
    {children}
  </div>
);
