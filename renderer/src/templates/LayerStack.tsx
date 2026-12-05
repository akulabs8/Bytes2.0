import React from "react";
import type { TemplateProps } from "../Reel";
import type { Scene } from "../types";
import { colors } from "../theme";
import { cueTimeSec } from "../timing";
import { activeIndex, ContentArea, ramp, useSceneSec } from "./common";

/** Layers build up from the bottom of the stack as each cue is spoken. */
export const LayerStack: React.FC<TemplateProps<Extract<Scene, { template: "layer_stack" }>>> = ({ scene, accent }) => {
  const t = useSceneSec();
  const { layers } = scene.data;
  const n = layers.length;
  const times = layers.map((l, i) => cueTimeSec(scene, l.cue, i, n));
  const act = activeIndex(times, t);
  const h = n >= 5 ? 150 : 175;
  return (
    <ContentArea style={{ justifyContent: "center", gap: 22 }}>
      {layers.map((l, i) => {
        const shown = i <= act ? ramp(t, times[i], 0.4) : 0.0;
        const hot = i === act;
        return (
          <div
            key={i}
            style={{
              height: h,
              opacity: 0.25 + 0.75 * shown,
              transform: `translateY(${(1 - shown) * 30}px) scale(${hot ? 1.03 : 1})`,
              borderRadius: 26,
              background: hot ? `linear-gradient(90deg, ${accent}40, ${accent}10)` : colors.panel,
              border: `3px solid ${hot ? accent : i < act ? `${accent}66` : colors.panelBorder}`,
              boxShadow: hot ? `0 0 50px ${accent}60` : "0 12px 30px rgba(0,0,0,0.35)",
              display: "flex",
              alignItems: "center",
              padding: "0 40px",
              gap: 32,
            }}
          >
            <div style={{ fontSize: 34, fontWeight: 900, color: shown > 0 ? accent : colors.muted, width: 56 }}>{String(i + 1).padStart(2, "0")}</div>
            <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
              <div style={{ fontSize: 48, fontWeight: 800, whiteSpace: "nowrap" }}>{l.label}</div>
              {l.note ? <div style={{ fontSize: 30, color: colors.muted, fontWeight: 600, opacity: shown }}>{l.note}</div> : null}
            </div>
          </div>
        );
      })}
    </ContentArea>
  );
};
