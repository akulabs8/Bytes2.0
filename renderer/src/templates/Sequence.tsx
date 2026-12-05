import React from "react";
import type { TemplateProps } from "../Reel";
import type { Scene } from "../types";
import { colors } from "../theme";
import { cueTimeSec } from "../timing";
import { activeIndex, ContentArea, ramp, usePop, useSceneSec } from "./common";
import { Icon } from "./icons";

const W = 900;
const H = 1080;
const HEAD = 200;

export const Sequence: React.FC<TemplateProps<Extract<Scene, { template: "sequence" }>>> = ({ scene, accent }) => {
  const t = useSceneSec();
  const { actors, messages } = scene.data;
  const colW = W / actors.length;
  const x = new Map(actors.map((a, i) => [a.id, colW * (i + 0.5)]));
  const times = messages.map((m, i) => cueTimeSec(scene, m.cue, i, messages.length));
  const act = activeIndex(times, t);
  const rowH = Math.min(230, (H - HEAD - 120) / Math.max(1, messages.length));
  return (
    <ContentArea style={{ alignItems: "center", justifyContent: "center" }}>
      <div style={{ position: "relative", width: W, height: H }}>
        <svg width={W} height={H} style={{ position: "absolute", inset: 0 }}>
          <defs>
            <marker id="sa" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto">
              <path d="M0,0 L10,5 L0,10 z" fill={colors.muted} />
            </marker>
            <marker id="sb" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto">
              <path d="M0,0 L10,5 L0,10 z" fill={accent} />
            </marker>
          </defs>
          {actors.map((a) => (
            <line key={a.id} x1={x.get(a.id)} y1={HEAD} x2={x.get(a.id)} y2={H - 10} stroke={colors.panelBorder} strokeWidth={4} strokeDasharray="10 12" />
          ))}
          {messages.map((m, i) => {
            const p = ramp(t, times[i], 0.45);
            if (p <= 0) return null;
            const y = HEAD + 110 + i * rowH;
            const x0 = x.get(m.from)!;
            const x1 = x.get(m.to)!;
            const dir = Math.sign(x1 - x0);
            const end = x0 + (x1 - x0 - dir * 8) * p;
            const hot = i === act;
            return (
              <g key={i} opacity={hot ? 1 : 0.6}>
                <line x1={x0} y1={y} x2={end} y2={y} stroke={hot ? accent : colors.muted} strokeWidth={hot ? 6 : 4} strokeDasharray={m.dashed ? "14 10" : undefined} markerEnd={p > 0.9 ? (hot ? "url(#sb)" : "url(#sa)") : undefined} />
                <text x={(x0 + x1) / 2} y={y - 18} textAnchor="middle" fill={hot ? colors.text : colors.muted} fontSize={36} fontWeight={800} opacity={ramp(t, times[i] + 0.2)}>
                  {m.label}
                </text>
              </g>
            );
          })}
        </svg>
        {actors.map((a, i) => (
          <Actor key={a.id} cx={x.get(a.id)!} w={Math.min(260, colW - 20)} label={a.label} icon={a.icon} accent={accent} delay={2 + i * 4} />
        ))}
      </div>
    </ContentArea>
  );
};

const Actor: React.FC<{ cx: number; w: number; label: string; icon: any; accent: string; delay: number }> = ({ cx, w, label, icon, accent, delay }) => {
  const pop = usePop(delay, 13);
  return (
    <div style={{ position: "absolute", left: cx - w / 2, top: 0, width: w, height: HEAD - 10, transform: `scale(${pop})`, background: colors.panel, border: `3px solid ${colors.panelBorder}`, borderRadius: 24, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: 8 }}>
      <Icon name={icon} size={60} color={accent} />
      <div style={{ fontSize: w < 220 ? 32 : 38, fontWeight: 800, whiteSpace: "nowrap" }}>{label}</div>
    </div>
  );
};
