import React from "react";
import type { TemplateProps } from "../Reel";
import type { Badge, ComparisonSide, Scene } from "../types";
import { colors } from "../theme";
import { ContentArea, Pill, usePop } from "./common";
import { FPS, SCENE_PAD_SEC } from "../theme";
import { sceneDurationSec } from "../timing";

const badgeColor = (b: Badge) => (b === "bottleneck" ? colors.bad : b === "optimized" ? colors.good : colors.warn);
const badgeText = (b: Badge) => (b === "bottleneck" ? "Bottleneck" : b === "optimized" ? "Optimized" : "Trade-off");

const Side: React.FC<{ side: ComparisonSide; delay: number }> = ({ side, delay }) => {
  const pop = usePop(delay, 16);
  const c = badgeColor(side.badge);
  return (
    <div
      style={{
        flex: 1,
        opacity: pop,
        transform: `translateY(${(1 - pop) * 40}px)`,
        background: colors.panel,
        border: `2px solid ${colors.panelBorder}`,
        borderTop: `8px solid ${c}`,
        borderRadius: 28,
        padding: "36px 40px",
        display: "flex",
        flexDirection: "column",
        gap: 22,
      }}
    >
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 20 }}>
        <div style={{ fontSize: 58, fontWeight: 900 }}>{side.title}</div>
        <Pill color={c} size={24}>
          {badgeText(side.badge)}
        </Pill>
      </div>
      {side.points.map((p, i) => (
        <div key={i} style={{ fontSize: 36, color: colors.muted, lineHeight: 1.3 }}>
          • {p}
        </div>
      ))}
      <div style={{ display: "flex", gap: 40, marginTop: "auto" }}>
        {side.metrics.map((m, i) => (
          <div key={i}>
            <div style={{ fontSize: 56, fontWeight: 900, color: c }}>{m.value}</div>
            <div style={{ fontSize: 26, color: colors.muted, textTransform: "uppercase", letterSpacing: 1 }}>
              {m.label}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};

export const SplitComparison: React.FC<TemplateProps<Extract<Scene, { template: "split_comparison" }>>> = ({
  scene,
}) => {
  // Reveal the second half once the narration is roughly halfway through.
  const half = Math.round(((sceneDurationSec(scene) - SCENE_PAD_SEC) * 0.45) * FPS);
  return (
    <ContentArea style={{ gap: 32, paddingTop: 40 }}>
      <Side side={scene.data.top} delay={2} />
      <div style={{ textAlign: "center", fontSize: 34, fontWeight: 800, color: colors.muted, letterSpacing: 4 }}>VS</div>
      <Side side={scene.data.bottom} delay={half} />
    </ContentArea>
  );
};
