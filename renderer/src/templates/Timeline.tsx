import React from "react";
import type { TemplateProps } from "../Reel";
import type { Scene } from "../types";
import { colors } from "../theme";
import { cueTimeSec } from "../timing";
import { activeIndex, ContentArea, ramp, useSceneSec } from "./common";

export const Timeline: React.FC<TemplateProps<Extract<Scene, { template: "timeline" }>>> = ({ scene, accent }) => {
  const t = useSceneSec();
  const { events } = scene.data;
  const times = events.map((e, i) => cueTimeSec(scene, e.cue, i, events.length));
  const act = activeIndex(times, t);
  const gap = 900 / events.length;
  const fill = act < 0 ? 0 : Math.min(1, (act + ramp(t, times[act], 0.6)) / events.length);
  return (
    <ContentArea style={{ justifyContent: "center" }}>
      <div style={{ position: "relative", height: 900 }}>
        <div style={{ position: "absolute", left: 38, top: gap / 2, height: gap * (events.length - 1), width: 8, borderRadius: 4, background: colors.panelBorder }}>
          <div style={{ height: `${Math.min(100, fill * 100 * (events.length / Math.max(1, events.length - 1)))}%`, width: "100%", borderRadius: 4, background: accent }} />
        </div>
        {events.map((e, i) => {
          const s = i <= act ? ramp(t, times[i], 0.4) : 0;
          const hot = i === act;
          return (
            <div key={i} style={{ position: "absolute", top: gap * i + gap / 2 - 60, left: 0, right: 0, height: 120, display: "flex", alignItems: "center", gap: 36, opacity: 0.3 + 0.7 * s, transform: `translateX(${(1 - s) * 40}px)` }}>
              <div style={{ width: 84, height: 84, flexShrink: 0, borderRadius: 42, background: s > 0 ? accent : colors.panel, border: `4px solid ${s > 0 ? accent : colors.panelBorder}`, boxShadow: hot ? `0 0 40px ${accent}` : undefined, marginLeft: 0 }} />
              <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                <div style={{ fontSize: 34, fontWeight: 800, color: accent, letterSpacing: 1 }}>{e.time}</div>
                <div style={{ fontSize: 46, fontWeight: 800, lineHeight: 1.15 }}>{e.label}</div>
              </div>
            </div>
          );
        })}
      </div>
    </ContentArea>
  );
};
