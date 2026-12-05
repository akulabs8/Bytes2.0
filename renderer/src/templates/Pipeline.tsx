import React from "react";
import type { TemplateProps } from "../Reel";
import type { Scene } from "../types";
import { colors } from "../theme";
import { cueTimeSec } from "../timing";
import { activeIndex, ContentArea, ramp, usePop, useSceneSec } from "./common";
import { Icon } from "./icons";

export const Pipeline: React.FC<TemplateProps<Extract<Scene, { template: "pipeline" }>>> = ({ scene, accent }) => {
  const t = useSceneSec();
  const { stages } = scene.data;
  const times = stages.map((s, i) => cueTimeSec(scene, s.cue, i, stages.length));
  const act = activeIndex(times, t);
  const cardH = stages.length >= 5 ? 150 : 172;
  return (
    <ContentArea style={{ justifyContent: "center" }}>
      {stages.map((s, i) => (
        <React.Fragment key={i}>
          {i > 0 ? <Connector accent={accent} flowing={act >= i} t={t} /> : null}
          <Stage index={i} label={s.label} detail={s.detail} icon={s.icon} h={cardH} accent={accent} state={i === act ? "active" : i < act ? "done" : "idle"} lit={i === act ? ramp(t, times[i]) : 0} />
        </React.Fragment>
      ))}
    </ContentArea>
  );
};

const Connector: React.FC<{ accent: string; flowing: boolean; t: number }> = ({ accent, flowing, t }) => (
  <div style={{ height: 56, marginLeft: 96, width: 8, position: "relative", overflow: "hidden", borderRadius: 4, background: colors.panelBorder }}>
    {flowing
      ? [0, 1].map((k) => (
          <div key={k} style={{ position: "absolute", left: 0, width: 8, height: 18, borderRadius: 4, background: accent, top: (((t * 90 + k * 37) % 74) - 18) }} />
        ))
      : null}
  </div>
);

const Stage: React.FC<{ index: number; label: string; detail?: string | null; icon: any; h: number; accent: string; state: "idle" | "active" | "done"; lit: number }> = ({ index, label, detail, icon, h, accent, state, lit }) => {
  const pop = usePop(3 + index * 5, 14);
  const on = state !== "idle";
  return (
    <div
      style={{
        height: h,
        display: "flex",
        alignItems: "center",
        gap: 30,
        padding: "0 36px",
        transform: `translateX(${(1 - pop) * -80}px) scale(${1 + 0.04 * lit})`,
        opacity: pop * (state === "idle" ? 0.55 : 1),
        background: state === "active" ? `linear-gradient(90deg, ${accent}30, ${colors.panel} 70%)` : colors.panel,
        border: `3px solid ${state === "active" ? accent : colors.panelBorder}`,
        borderRadius: 28,
        boxShadow: state === "active" ? `0 0 ${50 * lit}px ${accent}70` : "0 14px 36px rgba(0,0,0,0.4)",
      }}
    >
      <div style={{ width: 120, height: 120, flexShrink: 0, borderRadius: 30, background: on ? `${accent}26` : "rgba(255,255,255,0.05)", display: "flex", alignItems: "center", justifyContent: "center", position: "relative" }}>
        <Icon name={state === "done" ? "check" : icon} size={64} color={on ? accent : colors.muted} />
        <div style={{ position: "absolute", top: -12, left: -12, width: 46, height: 46, borderRadius: 23, background: on ? accent : colors.panelBorder, color: colors.bg, fontSize: 26, fontWeight: 900, display: "flex", alignItems: "center", justifyContent: "center" }}>
          {index + 1}
        </div>
      </div>
      <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
        <div style={{ fontSize: 50, fontWeight: 800, whiteSpace: "nowrap" }}>{label}</div>
        {detail ? <div style={{ fontSize: 32, color: colors.muted, fontWeight: 600 }}>{detail}</div> : null}
      </div>
    </div>
  );
};
