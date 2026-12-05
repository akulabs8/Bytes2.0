import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import type { TemplateProps } from "../Reel";
import type { Scene } from "../types";
import { colors } from "../theme";
import { ContentArea, Pill, SourceBadge, usePop } from "./common";

export const TakeawayCard: React.FC<TemplateProps<Extract<Scene, { template: "takeaway_card" }>>> = ({
  scene,
  accent,
  sourceLabel,
}) => {
  const frame = useCurrentFrame();
  const pop = usePop(2, 16);
  return (
    <ContentArea style={{ justifyContent: "center", gap: 56 }}>
      <div style={{ alignSelf: "flex-start" }}>
        <Pill color={accent}>Takeaway</Pill>
      </div>
      <div
        style={{
          transform: `scale(${0.92 + 0.08 * pop})`,
          opacity: pop,
          background: colors.panel,
          border: `2px solid ${colors.panelBorder}`,
          borderLeft: `10px solid ${accent}`,
          borderRadius: 28,
          padding: "56px 52px",
          fontSize: 66,
          fontWeight: 800,
          lineHeight: 1.2,
        }}
      >
        {scene.data.takeaway}
      </div>
      {scene.data.next ? (
        <div
          style={{
            opacity: interpolate(frame, [24, 36], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }),
            display: "flex",
            alignItems: "center",
            gap: 18,
            fontSize: 40,
            fontWeight: 800,
            color: colors.text,
            padding: "26px 34px",
            borderRadius: 24,
            border: `2px dashed ${accent}`,
            background: `${accent}14`,
          }}
        >
          <span style={{ color: accent }}>Next →</span>
          {scene.data.next}
        </div>
      ) : null}
      <div style={{ opacity: interpolate(frame, [18, 30], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) }}>
        <SourceBadge label={sourceLabel} accent={accent} />
      </div>
    </ContentArea>
  );
};
