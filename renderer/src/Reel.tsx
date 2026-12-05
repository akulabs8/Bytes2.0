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
import { Architecture } from "./templates/Architecture";
import { Pipeline } from "./templates/Pipeline";
import { Sequence as SequenceDiagram } from "./templates/Sequence";
import { LayerStack } from "./templates/LayerStack";
import { Stat } from "./templates/Stat";
import { Timeline } from "./templates/Timeline";
import { SeriesCard } from "./templates/SeriesCard";
import { Presenter } from "./Presenter";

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
    case "architecture":
      return <Architecture scene={scene} accent={accent} sourceLabel={sourceLabel} />;
    case "pipeline":
      return <Pipeline scene={scene} accent={accent} sourceLabel={sourceLabel} />;
    case "sequence":
      return <SequenceDiagram scene={scene} accent={accent} sourceLabel={sourceLabel} />;
    case "layer_stack":
      return <LayerStack scene={scene} accent={accent} sourceLabel={sourceLabel} />;
    case "stat":
      return <Stat scene={scene} accent={accent} sourceLabel={sourceLabel} />;
    case "timeline":
      return <Timeline scene={scene} accent={accent} sourceLabel={sourceLabel} />;
    case "series_card":
      return <SeriesCard scene={scene} accent={accent} sourceLabel={sourceLabel} />;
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

/** Music sits under the voice: quieter while someone is speaking, fading in and out at the ends. */
const musicVolume = (f: number, sb: Storyboard, starts: number[]) => {
  const total = starts.length ? starts[starts.length - 1] + sceneFrames(sb.scenes[sb.scenes.length - 1]) : 0;
  const i = Math.max(0, starts.findIndex((s, k) => f >= s && (k === starts.length - 1 || f < starts[k + 1])));
  const speechEnd = starts[i] + (sb.scenes[i]?.audio?.durationSec ?? 0) * FPS;
  const speaking = f >= starts[i] + 3 && f < speechEnd;
  const base = speaking ? 0.07 : 0.16;
  const fade = Math.min(1, f / 20, Math.max(0, total - f) / 30);
  return base * fade;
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
            {sb.presenter ? (
              <Presenter
                spec={sb.presenter.photo ? { ...sb.presenter, photo: audioUrl(sb.presenter.photo) } : sb.presenter}
                accent={accent}
                audioSrc={scene.audio?.src ? audioUrl(scene.audio.src) : undefined}
                first={i === 0}
                last={i === sb.scenes.length - 1}
                sceneStartFrame={starts[i]}
              />
            ) : null}
            <Captions scene={scene} accent={accent} presenter={!!sb.presenter} />
          </Sequence>
        );
      })}
      <TopBar sb={sb} starts={starts} accent={accent} />
      {sb.theme?.music ? <Audio src={audioUrl(sb.theme.music)} volume={(f) => musicVolume(f, sb, starts)} /> : null}
      {sb.series ? (
        <div style={{ position: "absolute", top: 88, left: SAFE.left, display: "flex", alignItems: "center", gap: 14, fontSize: 26, fontWeight: 800, letterSpacing: 1.5 }}>
          <span style={{ color: colors.bg, background: accent, padding: "4px 14px", borderRadius: 999 }}>
            PART {sb.series.part}/{sb.series.total}
          </span>
          <span style={{ color: "rgba(230,237,247,0.75)" }}>{sb.series.title}</span>
        </div>
      ) : null}
      {sb.theme?.watermark && !sb.series ? (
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
