import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import type { TemplateProps } from "../Reel";
import type { Scene } from "../types";
import { colors } from "../theme";
import { ContentArea, Pill, SourceBadge, usePop } from "./common";

export const TitleHook: React.FC<TemplateProps<Extract<Scene, { template: "title_hook" }>>> = ({
  scene,
  accent,
  sourceLabel,
}) => {
  const frame = useCurrentFrame();
  const words = scene.data.headline.split(/\s+/);
  const kickerPop = usePop(0);
  return (
    <ContentArea style={{ justifyContent: "center", gap: 48 }}>
      {scene.data.kicker ? (
        <div style={{ transform: `scale(${kickerPop})`, transformOrigin: "left center", alignSelf: "flex-start" }}>
          <Pill color={accent}>{scene.data.kicker}</Pill>
        </div>
      ) : null}
      <div style={{ fontSize: 112, fontWeight: 900, lineHeight: 1.05, letterSpacing: -2 }}>
        {words.map((w, i) => {
          const start = 4 + i * 4;
          const o = interpolate(frame, [start, start + 8], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
          const y = interpolate(frame, [start, start + 8], [30, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
          const isLast = i === words.length - 1;
          return (
            <span
              key={i}
              style={{
                display: "inline-block",
                marginRight: 26,
                opacity: o,
                transform: `translateY(${y}px)`,
                color: isLast ? accent : colors.text,
              }}
            >
              {w}
            </span>
          );
        })}
      </div>
      <div style={{ opacity: interpolate(frame, [20, 32], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) }}>
        <SourceBadge label={sourceLabel} accent={accent} />
      </div>
    </ContentArea>
  );
};
