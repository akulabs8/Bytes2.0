import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import type { TemplateProps } from "../Reel";
import type { Scene } from "../types";
import { colors } from "../theme";
import { cueTimeSec } from "../timing";
import { activeIndex, ContentArea, ramp, usePop, useSceneSec } from "./common";
import { Icon } from "./icons";

const W = 900;
const H = 1080;
type Box = { x: number; y: number; w: number; h: number };

/** One column for up to 3 components, otherwise rows of two (an odd last one is centred). */
const layout = (n: number): Box[] => {
  if (n <= 3) {
    const h = 170;
    const gap = (H - 120 - n * h) / (n + 1);
    return Array.from({ length: n }, (_, i) => ({ x: 170, y: gap + i * (h + gap), w: 560, h }));
  }
  const rows = Math.ceil(n / 2);
  const h = 190;
  const w = 360;
  const gap = (H - 120 - rows * h) / (rows + 1);
  return Array.from({ length: n }, (_, i) => {
    const r = Math.floor(i / 2);
    const alone = i === n - 1 && n % 2 === 1;
    const x = alone ? (W - w) / 2 : i % 2 === 0 ? 40 : W - 40 - w;
    return { x, y: gap + r * (h + gap), w, h };
  });
};

const center = (b: Box) => ({ x: b.x + b.w / 2, y: b.y + b.h / 2 });

/** Where the segment from a's centre towards b leaves a's rectangle. */
const exitPoint = (a: Box, b: Box, pad = 10) => {
  const c = center(a);
  const d = center(b);
  const dx = d.x - c.x;
  const dy = d.y - c.y;
  const sx = dx === 0 ? Infinity : (a.w / 2 + pad) / Math.abs(dx);
  const sy = dy === 0 ? Infinity : (a.h / 2 + pad) / Math.abs(dy);
  const s = Math.min(sx, sy);
  return { x: c.x + dx * s, y: c.y + dy * s };
};

export const Architecture: React.FC<TemplateProps<Extract<Scene, { template: "architecture" }>>> = ({ scene, accent }) => {
  const frame = useCurrentFrame();
  const t = useSceneSec();
  const { components, links, steps } = scene.data;
  const boxes = layout(components.length);
  const byId = new Map(components.map((c, i) => [c.id, boxes[i]]));
  const times = steps.map((s, i) => cueTimeSec(scene, s.cue, i, steps.length));
  const act = activeIndex(times, t);
  const focus = new Set(act >= 0 ? steps[act].focus : []);
  const stepRamp = act >= 0 ? ramp(t, times[act]) : 0;

  // Group boxes: the bounding box of each group's members.
  const groups = new Map<string, Box[]>();
  components.forEach((c, i) => c.group && groups.set(c.group, [...(groups.get(c.group) ?? []), boxes[i]]));

  return (
    <ContentArea style={{ alignItems: "center", justifyContent: "center" }}>
      <div style={{ position: "relative", width: W, height: H }}>
        <svg width={W} height={H} style={{ position: "absolute", inset: 0, overflow: "visible" }}>
          <defs>
            <marker id="aa" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">
              <path d="M0,0 L10,5 L0,10 z" fill={colors.muted} />
            </marker>
            <marker id="ab" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">
              <path d="M0,0 L10,5 L0,10 z" fill={accent} />
            </marker>
          </defs>
          {[...groups.entries()].map(([name, bs], gi) => {
            const x0 = Math.min(...bs.map((b) => b.x)) - 24;
            const y0 = Math.min(...bs.map((b) => b.y)) - 58;
            const x1 = Math.max(...bs.map((b) => b.x + b.w)) + 24;
            const y1 = Math.max(...bs.map((b) => b.y + b.h)) + 24;
            const o = interpolate(frame, [2, 14], [0, 1], { extrapolateRight: "clamp" });
            return (
              <g key={name} opacity={o}>
                <rect x={x0} y={y0} width={x1 - x0} height={y1 - y0} rx={30} fill={`${accent}0D`} stroke={`${accent}66`} strokeWidth={3} strokeDasharray="14 10" />
                <text x={x0 + 26} y={y0 + 40} fill={accent} fontSize={28} fontWeight={800} letterSpacing={2}>
                  {name.toUpperCase()}
                </text>
              </g>
            );
          })}
          {links.map((ln, i) => {
            const a = byId.get(ln.from);
            const b = byId.get(ln.to);
            if (!a || !b) return null;
            const p = exitPoint(a, b);
            const q = exitPoint(b, a, 14);
            const len = Math.hypot(q.x - p.x, q.y - p.y);
            const draw = interpolate(frame, [12 + i * 4, 26 + i * 4], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
            const hot = focus.has(ln.from) && focus.has(ln.to);
            const dim = focus.size > 0 && !hot;
            return (
              <g key={i} opacity={dim ? 0.35 : 1}>
                <line
                  x1={p.x}
                  y1={p.y}
                  x2={p.x + (q.x - p.x) * draw}
                  y2={p.y + (q.y - p.y) * draw}
                  stroke={hot ? accent : colors.muted}
                  strokeWidth={hot ? 6 : 4}
                  strokeDasharray={ln.dashed || hot ? "16 12" : undefined}
                  strokeDashoffset={hot ? -frame * 2.2 : 0}
                  markerEnd={draw > 0.95 ? (hot ? "url(#ab)" : "url(#aa)") : undefined}
                />
                {ln.label && draw > 0.9 && len > 120 ? (
                  <g>
                    <rect x={(p.x + q.x) / 2 - ln.label.length * 9 - 14} y={(p.y + q.y) / 2 - 22} width={ln.label.length * 18 + 28} height={44} rx={22} fill={colors.bg} stroke={hot ? accent : colors.panelBorder} strokeWidth={2} />
                    <text x={(p.x + q.x) / 2} y={(p.y + q.y) / 2 + 9} textAnchor="middle" fill={hot ? accent : colors.muted} fontSize={26} fontWeight={700}>
                      {ln.label}
                    </text>
                  </g>
                ) : null}
              </g>
            );
          })}
        </svg>
        {components.map((c, i) => (
          <Component key={c.id} box={boxes[i]} label={c.label} icon={c.icon} delay={3 + i * 4} accent={accent} lit={focus.has(c.id) ? stepRamp : 0} dim={focus.size > 0 && !focus.has(c.id)} />
        ))}
        {steps.map((s, i) =>
          s.caption ? (
            <div
              key={i}
              style={{
                position: "absolute",
                bottom: 0,
                width: W,
                textAlign: "center",
                fontSize: 44,
                fontWeight: 800,
                color: accent,
                opacity: i === act ? ramp(t, times[i]) : 0,
              }}
            >
              {s.caption}
            </div>
          ) : null,
        )}
      </div>
    </ContentArea>
  );
};

const Component: React.FC<{ box: Box; label: string; icon: any; delay: number; accent: string; lit: number; dim: boolean }> = ({ box, label, icon, delay, accent, lit, dim }) => {
  const pop = usePop(delay, 13);
  return (
    <div
      style={{
        position: "absolute",
        left: box.x,
        top: box.y,
        width: box.w,
        height: box.h,
        transform: `scale(${pop * (1 + 0.06 * lit)})`,
        opacity: dim ? 0.4 : 1,
        borderRadius: 26,
        background: lit > 0.02 ? `linear-gradient(160deg, ${accent}2E, ${colors.panel})` : colors.panel,
        border: `3px solid ${lit > 0.02 ? accent : colors.panelBorder}`,
        boxShadow: lit > 0.02 ? `0 0 ${48 * lit}px ${accent}80` : "0 16px 40px rgba(0,0,0,0.45)",
        display: "flex",
        flexDirection: box.w > 400 ? "row" : "column",
        alignItems: "center",
        justifyContent: "center",
        gap: box.w > 400 ? 26 : 14,
      }}
    >
      <div style={{ width: 84, height: 84, borderRadius: 22, background: `${accent}1F`, display: "flex", alignItems: "center", justifyContent: "center" }}>
        <Icon name={icon} size={52} color={accent} />
      </div>
      <div style={{ fontSize: 40, fontWeight: 800, whiteSpace: "nowrap" }}>{label}</div>
    </div>
  );
};
