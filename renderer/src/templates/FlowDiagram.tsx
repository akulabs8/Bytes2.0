import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import type { TemplateProps } from "../Reel";
import type { FlowNode, NodeKind, Scene } from "../types";
import { colors, FPS } from "../theme";
import { cueTimeSec } from "../timing";
import { ContentArea, usePop } from "./common";

// Drawing space inside the content area (SVG viewBox units = px).
const W = 880;
const H = 1080;

type Pt = { x: number; y: number };

const kindIcon: Record<NodeKind, string> = {
  client: "◉",
  server: "▣",
  cache: "⚡",
  database: "◍",
  queue: "≡",
  key: "●",
  service: "◆",
};

const SEG_SEC = 1.1; // seconds a packet takes to cross one edge

/** Ring layout: nodes sit clockwise around a circle in array order (12 o'clock first). */
const ringGeometry = (nodes: FlowNode[]) => {
  const c = { x: W / 2, y: H / 2 - 20 };
  const r = 330;
  const angle = (i: number) => -Math.PI / 2 + (i / nodes.length) * Math.PI * 2;
  const pos = new Map<string, Pt>();
  const ang = new Map<string, number>();
  nodes.forEach((n, i) => {
    const a = angle(i);
    ang.set(n.id, a);
    pos.set(n.id, { x: c.x + r * Math.cos(a), y: c.y + r * Math.sin(a) });
  });
  return { c, r, pos, ang };
};

const verticalGeometry = (nodes: FlowNode[]) => {
  const pos = new Map<string, Pt>();
  const gap = H / (nodes.length + 1);
  nodes.forEach((n, i) => pos.set(n.id, { x: W / 2, y: gap * (i + 1) }));
  return { pos };
};

/** Point along an edge; ring edges travel clockwise along the arc. */
const pointOnEdge = (
  layout: "vertical" | "ring",
  from: string,
  to: string,
  p: number,
  geo: ReturnType<typeof ringGeometry> | ReturnType<typeof verticalGeometry>,
): Pt => {
  if (layout === "ring") {
    const g = geo as ReturnType<typeof ringGeometry>;
    const a0 = g.ang.get(from)!;
    let a1 = g.ang.get(to)!;
    while (a1 <= a0) a1 += Math.PI * 2;
    const a = a0 + (a1 - a0) * p;
    return { x: g.c.x + g.r * Math.cos(a), y: g.c.y + g.r * Math.sin(a) };
  }
  const a = geo.pos.get(from)!;
  const b = geo.pos.get(to)!;
  const bend = Math.abs(b.y - a.y) > H / 3 ? 260 : 0; // skip-level edges curve out
  const cx = (a.x + b.x) / 2 + bend;
  const cy = (a.y + b.y) / 2;
  const q = 1 - p;
  return { x: q * q * a.x + 2 * q * p * cx + p * p * b.x, y: q * q * a.y + 2 * q * p * cy + p * p * b.y };
};

const edgePath = (layout: "vertical" | "ring", from: string, to: string, geo: any): string => {
  const pts = Array.from({ length: 33 }, (_, i) => pointOnEdge(layout, from, to, i / 32, geo));
  return pts.map((p, i) => `${i ? "L" : "M"}${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
};

const NodeView: React.FC<{ node: FlowNode; at: Pt; delay: number; accent: string; lit: number; wide: boolean }> = ({
  node,
  at,
  delay,
  accent,
  lit,
  wide,
}) => {
  const pop = usePop(delay, 13);
  const isKey = node.kind === "key";
  const w = isKey ? 200 : wide ? 460 : 300;
  const h = isKey ? 76 : 110;
  return (
    <div
      style={{
        position: "absolute",
        left: at.x - w / 2,
        top: at.y - h / 2,
        width: w,
        height: h,
        transform: `scale(${pop * (1 + 0.08 * lit)})`,
        borderRadius: isKey ? 999 : 22,
        background: isKey ? `${colors.warn}26` : colors.panel,
        border: `3px solid ${lit > 0.01 ? accent : isKey ? colors.warn : colors.panelBorder}`,
        boxShadow: lit > 0.01 ? `0 0 ${40 * lit}px ${accent}` : "0 16px 40px rgba(0,0,0,0.4)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        gap: 14,
        whiteSpace: "nowrap",
        fontSize: isKey ? 30 : 38,
        fontWeight: 800,
        color: isKey ? colors.warn : colors.text,
      }}
    >
      <span style={{ color: isKey ? colors.warn : accent }}>{kindIcon[node.kind]}</span>
      {node.label}
    </div>
  );
};

export const FlowDiagram: React.FC<TemplateProps<Extract<Scene, { template: "flow_diagram" }>>> = ({
  scene,
  accent,
}) => {
  const frame = useCurrentFrame();
  const t = frame / FPS;
  const { layout, nodes, edges, packets } = scene.data;
  const geo = layout === "ring" ? ringGeometry(nodes) : verticalGeometry(nodes);

  const packetTimes = packets.map((p, i) => cueTimeSec(scene, p.cue, i, packets.length));
  // How strongly each node glows: a packet recently arrived there.
  const glow = new Map<string, number>();
  packets.forEach((pk, i) => {
    const end = packetTimes[i] + (pk.path.length - 1) * SEG_SEC;
    const last = pk.path[pk.path.length - 1];
    const g = interpolate(t - end, [0, 0.15, 1.2], [0, 1, 0.25], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
    glow.set(last, Math.max(glow.get(last) ?? 0, t >= end ? g : 0));
  });

  const ringDraw = interpolate(frame, [0, 24], [0, 1], { extrapolateRight: "clamp" });

  return (
    <ContentArea style={{ justifyContent: "center", alignItems: "center" }}>
      <div style={{ position: "relative", width: W, height: H }}>
        <svg width={W} height={H} style={{ position: "absolute", inset: 0 }}>
          <defs>
            <marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto">
              <path d="M0,0 L10,5 L0,10 z" fill={colors.muted} />
            </marker>
          </defs>
          {layout === "ring" ? (
            <circle
              cx={(geo as any).c.x}
              cy={(geo as any).c.y}
              r={(geo as any).r}
              fill="none"
              stroke={colors.panelBorder}
              strokeWidth={10}
              strokeDasharray={2 * Math.PI * (geo as any).r}
              strokeDashoffset={(1 - ringDraw) * 2 * Math.PI * (geo as any).r}
            />
          ) : null}
          {edges.map((e, i) => {
            const draw = interpolate(frame, [10 + i * 5, 26 + i * 5], [0, 1], {
              extrapolateLeft: "clamp",
              extrapolateRight: "clamp",
            });
            return (
              <path
                key={i}
                d={edgePath(layout, e.from, e.to, geo)}
                fill="none"
                stroke={colors.muted}
                strokeWidth={4}
                strokeDasharray="1400"
                strokeDashoffset={(1 - draw) * 1400}
                opacity={0.8}
                markerEnd={layout === "vertical" ? "url(#arrow)" : undefined}
              />
            );
          })}
          {packets.map((pk, i) => {
            const local = t - packetTimes[i];
            const segs = pk.path.length - 1;
            if (segs < 1 || local < 0 || local > segs * SEG_SEC + 0.2) return null;
            const s = Math.min(segs - 1, Math.floor(local / SEG_SEC));
            const p = Math.min(1, (local - s * SEG_SEC) / SEG_SEC);
            const eased = p < 0.5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2;
            const pt = pointOnEdge(layout, pk.path[s], pk.path[s + 1], eased, geo);
            return (
              <g key={i}>
                <circle cx={pt.x} cy={pt.y} r={26} fill={accent} opacity={0.25} />
                <circle cx={pt.x} cy={pt.y} r={14} fill={accent} />
              </g>
            );
          })}
        </svg>
        {nodes.map((n, i) => (
          <NodeView key={n.id} node={n} at={geo.pos.get(n.id)!} delay={4 + i * 5} accent={accent} lit={glow.get(n.id) ?? 0} wide={layout === "vertical"} />
        ))}
        {packets.map((pk, i) => {
          if (!pk.label) return null;
          // Labels share one spot, so each one gives way when the next packet launches.
          const next = Math.min(...packetTimes.filter((x) => x > packetTimes[i]).map((x) => x - packetTimes[i]), Infinity);
          const end = Math.max(0.5, Math.min((pk.path.length - 1) * SEG_SEC + 1, next));
          // Cues can sit close together: keep the fade points strictly increasing.
          const fadeIn = Math.min(0.25, end / 3);
          const fadeOut = Math.max(fadeIn + 0.01, end - 0.3);
          const o = interpolate(t - packetTimes[i], [0, fadeIn, fadeOut, Math.max(end, fadeOut + 0.01)], [0, 1, 1, 0], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
          });
          return (
            <div
              key={`l${i}`}
              style={{
                position: "absolute",
                top: layout === "ring" ? H / 2 - 50 : 0,
                width: W,
                textAlign: "center",
                opacity: o,
                fontSize: 40,
                fontWeight: 800,
                color: accent,
              }}
            >
              {pk.label}
            </div>
          );
        })}
      </div>
    </ContentArea>
  );
};
