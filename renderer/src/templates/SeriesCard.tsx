import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import type { TemplateProps } from "../Reel";
import type { Scene } from "../types";
import { colors } from "../theme";
import { ContentArea, Pill, usePop } from "./common";
import { Icon } from "./icons";

/** Opens part 2+ of a series: where we are, and a short "previously". */
export const SeriesCard: React.FC<TemplateProps<Extract<Scene, { template: "series_card" }>>> = ({ scene, accent }) => {
  const frame = useCurrentFrame();
  const { part, total, series_title, heading, recap } = scene.data;
  const pop = usePop(2, 13);
  const o = (at: number) => interpolate(frame, [at, at + 10], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <ContentArea style={{ justifyContent: "center", gap: 44 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 20, opacity: o(0) }}>
        <Pill color={accent}>{series_title}</Pill>
      </div>
      <div style={{ display: "flex", alignItems: "baseline", gap: 24, transform: `scale(${0.9 + 0.1 * pop})`, transformOrigin: "left center" }}>
        <span style={{ fontSize: 150, fontWeight: 900, color: accent, lineHeight: 1 }}>Part {part}</span>
        <span style={{ fontSize: 60, fontWeight: 800, color: colors.muted }}>/ {total}</span>
      </div>
      <div style={{ display: "flex", gap: 14, opacity: o(6) }}>
        {Array.from({ length: total }, (_, i) => (
          <div key={i} style={{ flex: 1, height: 12, borderRadius: 6, background: i < part ? accent : "rgba(255,255,255,0.12)" }} />
        ))}
      </div>
      <div style={{ fontSize: 76, fontWeight: 900, lineHeight: 1.12, opacity: o(10) }}>{heading}</div>
      {recap.length ? (
        <div style={{ display: "flex", flexDirection: "column", gap: 18, marginTop: 10 }}>
          <div style={{ fontSize: 30, fontWeight: 800, letterSpacing: 3, color: colors.muted, opacity: o(18) }}>PREVIOUSLY</div>
          {recap.map((r, i) => (
            <div key={i} style={{ display: "flex", alignItems: "center", gap: 18, fontSize: 40, fontWeight: 700, opacity: o(22 + i * 6) }}>
              <Icon name="check" size={40} color={accent} />
              {r}
            </div>
          ))}
        </div>
      ) : null}
    </ContentArea>
  );
};
