import React from "react";
import { AbsoluteFill, Audio, Easing, interpolate, Sequence, staticFile, useCurrentFrame } from "remotion";
import { Scene, Storyboard } from "./types";
import { colors, fonts, FPS, SAFE, WIDTH } from "./theme";
import { sceneFrames } from "./timing";
import { Captions } from "./Captions";
import { GridBackground } from "./GridBackground";
import { TitleHook } from "./templates/TitleHook";
import { CodeSpotlight } from "./templates/CodeSpotlight";
import { FlowDiagram } from "./templates/FlowDiagram";
import { SplitComparison } from "./templates/SplitComparison";
import { TakeawayCard } from "./templates/TakeawayCard";

// Absolute URLs come from the Studio web app; relative paths are files in the render's public dir.
const audioUrl = (src: string) => (/^(https?:)?\//.test(src) ? src : staticFile(src));

export type TemplateProps<S extends Scene = Scene> = { scene: S; accent: string; sourceLabel: string };

const SceneBody: React.FC<TemplateProps> = ({ scene, accent, sourceLabel }) => {
  switch (scene.template) {
    case "title_hook":
      return <TitleHook scene={scene} accent={accent} sourceLabel={sourceLabel} />;
    case "code_spotlight":
      return <CodeSpotlight scene={scene} accent={accent} sourceLabel={sourceLabel} />;
    case "flow_diagram":
      return <FlowDiagram scene={scene} accent={accent} sourceLabel={sourceLabel} />;
    case "split_comparison":
      return <SplitComparison scene={scene} accent={accent} sourceLabel={sourceLabel} />;
    case "takeaway_card":
      return <TakeawayCard scene={scene} accent={accent} sourceLabel={sourceLabel} />;
  }
};

/** Fades/slides a scene in and out so cuts never feel abrupt. */
const SceneFrame: React.FC<{ frames: number; children: React.ReactNode }> = ({ frames, children }) => {
  const f = useCurrentFrame();
  const fadeIn = interpolate(f, [0, 8], [0, 1], { extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) });
  const fadeOut = interpolate(f, [frames - 6, frames], [1, 0], { extrapolateLeft: "clamp" });
  const y = interpolate(f, [0, 10], [36, 0], { extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) });
  return (
    <AbsoluteFill style={{ opacity: Math.min(fadeIn, fadeOut), transform: `translateY(${y}px)` }}>
      {children}
    </AbsoluteFill>
  );
};

const TopBar: React.FC<{ sb: Storyboard; starts: number[]; accent: string }> = ({ sb, starts, accent }) => {
  const f = useCurrentFrame();
  return (
    <div style={{ position: "absolute", top: 64, left: SAFE.left, right: SAFE.left, display: "flex", gap: 10 }}>
      {sb.scenes.map((s, i) => {
        const len = sceneFrames(s);
        const p = interpolate(f, [starts[i], starts[i] + len], [0, 1], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        });
        return (
          <div key={s.id} style={{ flex: 1, height: 6, borderRadius: 3, background: "rgba(255,255,255,0.12)" }}>
            <div style={{ width: `${p * 100}%`, height: "100%", borderRadius: 3, background: accent }} />
          </div>
        );
      })}
    </div>
  );
};

export const Reel: React.FC<{ storyboard: Storyboard }> = ({ storyboard: sb }) => {
  const accent = sb.theme?.accent || colors.accentDefault;
  const starts: number[] = [];
  sb.scenes.reduce((acc, s) => {
    starts.push(acc);
    return acc + sceneFrames(s);
  }, 0);

  return (
    <AbsoluteFill style={{ background: colors.bg, fontFamily: fonts.sans, color: colors.text }}>
      <GridBackground accent={accent} />
      {sb.scenes.map((scene, i) => {
        const frames = sceneFrames(scene);
        return (
          <Sequence key={scene.id} from={starts[i]} durationInFrames={frames} name={`${i + 1}. ${scene.template}`}>
            {scene.audio?.src ? <Audio src={audioUrl(scene.audio.src)} /> : null}
            <SceneFrame frames={frames}>
              <SceneBody scene={scene} accent={accent} sourceLabel={sb.source.label} />
            </SceneFrame>
            <Captions scene={scene} accent={accent} />
          </Sequence>
        );
      })}
      <TopBar sb={sb} starts={starts} accent={accent} />
      {sb.theme?.watermark ? (
        <div
          style={{
            position: "absolute",
            top: 92,
            width: WIDTH,
            textAlign: "center",
            fontSize: 26,
            letterSpacing: 1,
            color: "rgba(230,237,247,0.55)",
          }}
        >
          Animated with KnowledgeBytes
        </div>
      ) : null}
    </AbsoluteFill>
  );
};

export { FPS };
