import React from "react";
import { Highlight, themes } from "prism-react-renderer";
import { interpolate, useCurrentFrame } from "remotion";
import type { TemplateProps } from "../Reel";
import type { Scene } from "../types";
import { colors, fonts, FPS } from "../theme";
import { cueTimeSec } from "../timing";
import { ContentArea, usePop } from "./common";

const LINE_H = 58;

export const CodeSpotlight: React.FC<TemplateProps<Extract<Scene, { template: "code_spotlight" }>>> = ({
  scene,
  accent,
}) => {
  const frame = useCurrentFrame();
  const t = frame / FPS;
  const { code, language, filename, highlights } = scene.data;
  const lines = code.replace(/\n+$/, "").split("\n");

  const times = highlights.map((h, i) => cueTimeSec(scene, h.cue, i, highlights.length));
  let active = -1;
  times.forEach((ts, i) => {
    if (t >= ts) active = i;
  });
  const h = active >= 0 ? highlights[active] : null;
  // Ease the dimming in over ~0.3s after each highlight starts.
  const since = active >= 0 ? t - times[active] : 0;
  const focus = h ? interpolate(since, [0, 0.3], [0, 1], { extrapolateRight: "clamp" }) : 0;
  const pop = usePop(0, 18);

  const inFocus = (n: number) => !h || (n >= h.startLine && n <= h.endLine);
  const centerLine = h ? (h.startLine + h.endLine) / 2 : (lines.length + 1) / 2;
  const shift = (((lines.length + 1) / 2 - centerLine) * LINE_H * 0.35) * focus;

  return (
    <ContentArea style={{ justifyContent: "center", gap: 36 }}>
      <div
        style={{
          opacity: pop,
          transform: `translateY(${shift}px) scale(${1 + 0.04 * focus})`,
          background: "#0D1117",
          border: `2px solid ${colors.panelBorder}`,
          borderRadius: 24,
          overflow: "hidden",
          boxShadow: "0 30px 80px rgba(0,0,0,0.5)",
        }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 12,
            padding: "20px 28px",
            borderBottom: `2px solid ${colors.panelBorder}`,
            fontSize: 26,
            color: colors.muted,
          }}
        >
          {["#F87171", "#FBBF24", "#34D399"].map((c) => (
            <div key={c} style={{ width: 16, height: 16, borderRadius: 8, background: c }} />
          ))}
          <span style={{ marginLeft: 12, fontFamily: fonts.mono }}>{filename || language}</span>
        </div>
        <Highlight theme={themes.nightOwl} code={lines.join("\n")} language={language}>
          {({ tokens, getTokenProps }) => (
            <div style={{ padding: "24px 0", fontFamily: fonts.mono, fontSize: 34 }}>
              {tokens.map((line, i) => {
                const n = i + 1;
                const lit = inFocus(n);
                return (
                  <div
                    key={i}
                    style={{
                      display: "flex",
                      height: LINE_H,
                      alignItems: "center",
                      opacity: lit ? 1 : 1 - 0.72 * focus,
                      background: h && lit ? `${accent}${Math.round(0x22 * focus).toString(16).padStart(2, "0")}` : "transparent",
                      borderLeft: `6px solid ${h && lit && focus > 0.5 ? accent : "transparent"}`,
                    }}
                  >
                    <span style={{ width: 70, textAlign: "right", paddingRight: 24, color: "#4B5563" }}>{n}</span>
                    <span style={{ whiteSpace: "pre" }}>
                      {line.map((token, k) => {
                        const { key: _k, ...rest } = getTokenProps({ token, key: k });
                        return <span key={k} {...rest} />;
                      })}
                    </span>
                  </div>
                );
              })}
            </div>
          )}
        </Highlight>
      </div>
      <div style={{ minHeight: 120 }}>
        {h?.note ? (
          <div
            style={{
              opacity: focus,
              fontSize: 42,
              fontWeight: 700,
              color: colors.text,
              borderLeft: `8px solid ${accent}`,
              paddingLeft: 24,
            }}
          >
            {h.note}
          </div>
        ) : null}
      </div>
    </ContentArea>
  );
};
