import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import type { TemplateProps } from "../Reel";
import type { Scene } from "../types";
import { colors } from "../theme";
import { ContentArea, usePop } from "./common";

/** "~137k" -> {pre:"~", num:137, dec:0, post:"k"}; non-numeric values are shown as-is. */
const parse = (v: string) => {
  const m = v.match(/^([^\d]*)(\d+(?:[.,]\d+)?)(.*)$/);
  if (!m) return null;
  const raw = m[2].replace(",", ".");
  return { pre: m[1], num: parseFloat(raw), dec: raw.includes(".") ? raw.split(".")[1].length : 0, post: m[3] };
};

export const Stat: React.FC<TemplateProps<Extract<Scene, { template: "stat" }>>> = ({ scene, accent }) => {
  const frame = useCurrentFrame();
  const { value, label, bars = [] } = scene.data;
  const pop = usePop(2, 12);
  const p = parse(value);
  const k = interpolate(frame, [4, 34], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const eased = 1 - Math.pow(1 - k, 3);
  const shown = p ? `${p.pre}${(p.num * eased).toFixed(p.dec)}${p.post}` : value;
  const max = Math.max(1e-9, ...bars.map((b) => b.value));
  const match = bars.findIndex((b) => b.display === value);
  const hiIdx = match >= 0 ? match : bars.length - 1; // the bar the hero number refers to, else the last
  return (
    <ContentArea style={{ justifyContent: "center", gap: 60 }}>
      <div style={{ textAlign: "center", transform: `scale(${0.85 + 0.15 * pop})`, opacity: pop }}>
        <div style={{ fontSize: value.length > 6 ? 190 : 240, fontWeight: 900, lineHeight: 1, color: accent, textShadow: `0 0 60px ${accent}66`, fontVariantNumeric: "tabular-nums" }}>{shown}</div>
        <div style={{ fontSize: 52, fontWeight: 800, marginTop: 24, lineHeight: 1.2 }}>{label}</div>
      </div>
      {bars.length ? (
        <div style={{ display: "flex", flexDirection: "column", gap: 30 }}>
          {bars.map((b, i) => {
            const g = interpolate(frame, [30 + i * 8, 52 + i * 8], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
            const hot = i === hiIdx;
            return (
              <div key={i} style={{ display: "flex", flexDirection: "column", gap: 10, opacity: 0.3 + 0.7 * g }}>
                <div style={{ display: "flex", justifyContent: "space-between", fontSize: 34, fontWeight: 700 }}>
                  <span style={{ color: hot ? colors.text : colors.muted }}>{b.label}</span>
                  <span style={{ color: hot ? accent : colors.muted }}>{b.display}</span>
                </div>
                <div style={{ height: 34, borderRadius: 17, background: "rgba(255,255,255,0.07)" }}>
                  <div style={{ width: `${Math.max(3, (b.value / max) * 100) * g}%`, height: "100%", borderRadius: 17, background: hot ? accent : colors.muted }} />
                </div>
              </div>
            );
          })}
        </div>
      ) : null}
    </ContentArea>
  );
};
