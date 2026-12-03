import React from "react";
import { useCurrentFrame } from "remotion";
import { Scene } from "./types";
import { CAPTION_TOP, colors, FPS, SAFE } from "./theme";
import { sceneCaptions } from "./timing";

const GROUP = 4; // words on screen at once: short groups read best on mobile

export const Captions: React.FC<{ scene: Scene; accent: string }> = ({ scene, accent }) => {
  const t = useCurrentFrame() / FPS;
  const caps = sceneCaptions(scene);
  if (caps.length === 0) return null;
  let idx = caps.findIndex((c) => t >= c.startSec && t < c.endSec);
  if (idx === -1) idx = t < caps[0].startSec ? 0 : caps.length - 1;
  const start = Math.floor(idx / GROUP) * GROUP;
  const group = caps.slice(start, start + GROUP);
  return (
    <div
      style={{
        position: "absolute",
        top: CAPTION_TOP,
        left: SAFE.left,
        right: SAFE.right,
        display: "flex",
        flexWrap: "wrap",
        justifyContent: "center",
        gap: "0 16px",
        fontSize: 58,
        fontWeight: 800,
        lineHeight: 1.25,
        textAlign: "center",
        textShadow: "0 4px 18px rgba(0,0,0,0.85)",
      }}
    >
      {group.map((c, i) => (
        <span key={start + i} style={{ color: start + i === idx ? accent : colors.text }}>
          {c.text}
        </span>
      ))}
    </div>
  );
};
