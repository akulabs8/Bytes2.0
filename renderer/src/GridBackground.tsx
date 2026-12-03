import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { colors } from "./theme";

export const GridBackground: React.FC<{ accent: string }> = ({ accent }) => {
  const f = useCurrentFrame();
  const offset = (f * 0.4) % 60;
  return (
    <AbsoluteFill>
      <AbsoluteFill
        style={{
          backgroundImage: `linear-gradient(${colors.grid} 1px, transparent 1px), linear-gradient(90deg, ${colors.grid} 1px, transparent 1px)`,
          backgroundSize: "60px 60px",
          backgroundPosition: `0 ${offset}px`,
        }}
      />
      <AbsoluteFill
        style={{
          background: `radial-gradient(circle at 50% 30%, ${accent}22 0%, transparent 55%), radial-gradient(circle at 50% 110%, #000 10%, transparent 60%)`,
        }}
      />
    </AbsoluteFill>
  );
};
