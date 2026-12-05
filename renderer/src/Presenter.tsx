import React from "react";
import { Easing, Img, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { useAudioData, visualizeAudio } from "@remotion/media-utils";
import { Avatar, Presenter as PresenterSpec } from "./types";
import { colors, HEIGHT, SAFE } from "./theme";

/** The cartoon teacher: bottom-left, above the platform UI band. Captions make room for it. */
export const PRESENTER_W = 300;
export const PRESENTER_H = 348;
const TOP = HEIGHT - SAFE.bottom - PRESENTER_H + 10;

const shade = (hex: string, amt: number) => {
  const n = parseInt(hex.replace("#", ""), 16);
  const c = (v: number) => Math.max(0, Math.min(255, Math.round(v + amt * 255)));
  return `rgb(${c((n >> 16) & 255)},${c((n >> 8) & 255)},${c(n & 255)})`;
};

/** Mouth openness 0..1 from the scene's narration audio at this frame. */
const useVoiceLevel = (src: string): number => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const data = useAudioData(src);
  if (!data) return 0;
  const bins = visualizeAudio({ fps, frame, audioData: data, numberOfSamples: 32, smoothing: true });
  const speech = bins.slice(1, 12);
  const v = speech.reduce((a, b) => a + b, 0) / speech.length;
  return Math.min(1, Math.max(0, (v - 0.008) * 16));
};

const Hair: React.FC<{ a: Required<Avatar>; layer: "back" | "front" }> = ({ a, layer }) => {
  const c = a.hair_color;
  if (a.hair === "bald") return null;
  if (layer === "back") {
    if (a.hair === "long") return <path d="M58 110 Q56 40 125 38 Q194 40 192 110 L198 210 Q170 225 150 200 L100 200 Q80 225 52 210 Z" fill={c} />;
    if (a.hair === "bun") return <circle cx="125" cy="34" r="24" fill={c} />;
    if (a.hair === "curly")
      return (
        <g fill={c}>
          {[[70, 78], [86, 52], [112, 40], [140, 40], [166, 52], [182, 78], [62, 104], [188, 104]].map(([x, y], i) => (
            <circle key={i} cx={x} cy={y} r={22} />
          ))}
        </g>
      );
    return null;
  }
  switch (a.hair) {
    case "buzz":
      return <path d="M66 100 Q66 52 125 50 Q184 52 184 100 Q160 74 125 74 Q90 74 66 100 Z" fill={c} opacity={0.75} />;
    case "sweep": // short faded sides, top swept across into a fringe
      return (
        <g fill={c}>
          <path d="M64 112 Q66 92 70 84 L70 118 Z" opacity={0.55} />
          <path d="M186 112 Q184 92 180 84 L180 118 Z" opacity={0.55} />
          <path d="M66 104 Q56 34 130 32 Q196 36 186 100 Q182 78 170 70 Q172 84 164 88 Q150 70 128 76 Q120 92 104 94 Q110 82 104 78 Q92 92 72 92 Q68 96 66 104 Z" />
        </g>
      );
    case "short":
      return <path d="M62 104 Q58 46 125 42 Q192 46 188 104 Q178 76 150 70 Q128 86 96 74 Q74 80 62 104 Z" fill={c} />;
    case "medium":
      return <path d="M58 122 Q52 42 125 40 Q198 42 192 122 Q186 84 160 70 Q130 90 92 72 Q66 88 58 122 Z" fill={c} />;
    case "long":
    case "bun":
      return <path d="M62 112 Q60 46 125 44 Q190 46 188 112 Q172 72 125 70 Q78 72 62 112 Z" fill={c} />;
    case "curly":
      return (
        <g fill={c}>
          {[[82, 70], [106, 58], [132, 56], [158, 64], [176, 84], [72, 90]].map(([x, y], i) => (
            <circle key={i} cx={x} cy={y} r={18} />
          ))}
        </g>
      );
    default:
      return null;
  }
};

const Outfit: React.FC<{ a: Required<Avatar>; color: string }> = ({ a, color }) => (
  <g>
    <path d="M30 290 Q34 222 92 206 L158 206 Q216 222 220 290 Z" fill={color} />
    {a.outfit === "zip_hoodie" ? (
      <g>
        <path d="M98 206 L125 252 L152 206 Z" fill="#F1F0EA" />
        <path d="M84 204 Q96 236 125 262 M166 204 Q154 236 125 262" fill="none" stroke={shade(color, -0.12)} strokeWidth={12} strokeLinecap="round" />
        <line x1="125" y1="258" x2="125" y2="290" stroke="#1E1E1E" strokeWidth={4} />
        <rect x="120" y="252" width="10" height="16" rx="3" fill="#2A2A2A" />
      </g>
    ) : a.outfit === "kurta" ? (
      <g>
        <path d="M104 204 Q125 214 146 204 L146 214 Q125 224 104 214 Z" fill={shade(color, -0.15)} />
        <rect x="120" y="218" width="10" height="56" rx="3" fill={shade(color, -0.12)} />
        <circle cx="125" cy="230" r="3.5" fill="#C9A227" />
        <circle cx="125" cy="248" r="3.5" fill="#C9A227" />
      </g>
    ) : a.outfit === "hoodie" ? (
      <g>
        <path d="M88 206 Q125 246 162 206" fill="none" stroke={shade(color, -0.18)} strokeWidth={10} strokeLinecap="round" />
        <line x1="112" y1="232" x2="110" y2="262" stroke={shade(color, 0.25)} strokeWidth={4} strokeLinecap="round" />
        <line x1="138" y1="232" x2="140" y2="262" stroke={shade(color, 0.25)} strokeWidth={4} strokeLinecap="round" />
      </g>
    ) : a.outfit === "shirt" ? (
      <g fill={shade(color, 0.3)}>
        <path d="M100 204 L125 232 L112 244 L92 212 Z" />
        <path d="M150 204 L125 232 L138 244 L158 212 Z" />
      </g>
    ) : (
      <path d="M100 206 Q125 228 150 206" fill="none" stroke={shade(color, -0.2)} strokeWidth={6} />
    )}
  </g>
);

const HEAD = {
  round: "M63 116 Q63 44 125 44 Q187 44 187 116 Q187 188 125 188 Q63 188 63 116 Z",
  // longer face, defined jaw and chin
  oval: "M69 104 Q69 40 125 40 Q181 40 181 104 L179 140 Q174 186 125 198 Q76 186 71 140 Z",
};

const Eye: React.FC<{ a: Required<Avatar>; x: number; blink: number; id: string }> = ({ a, x, blink, id }) => {
  if (a.eye_shape !== "almond")
    return (
      <g transform={`translate(${x} 112) scale(1 ${blink})`}>
        <ellipse cx="0" cy="0" rx="11" ry="12" fill="#fff" />
        <circle cx="1" cy="1" r="7" fill={a.eyes} />
        <circle cx="3" cy="-2" r="2.2" fill="#fff" />
      </g>
    );
  const shape = "M-16 1 Q0 -11 16 0 Q2 9 -16 1 Z"; // relaxed, slightly hooded almond
  return (
    <g transform={`translate(${x} 114) scale(1 ${blink})`}>
      <clipPath id={id}>
        <path d={shape} />
      </clipPath>
      <path d={shape} fill="#F4EEE6" />
      <g clipPath={`url(#${id})`}>
        <circle cx="1" cy="1.5" r="7.5" fill={a.eyes} />
        <circle cx="1" cy="1.5" r="3.4" fill="#120C09" />
        <circle cx="3.5" cy="-1" r="1.8" fill="#fff" />
        <path d="M-18 -14 L18 -14 L18 -4 Q0 -10 -18 -3 Z" fill={shade(a.skin, -0.06)} />
      </g>
      <path d="M-17 1 Q0 -11 17 -1" fill="none" stroke="#1A1210" strokeWidth={3.2} strokeLinecap="round" />
    </g>
  );
};

const Face: React.FC<{ a: Required<Avatar>; level: number; blink: number; brow: number; uid: string }> = ({ a, level, blink, brow, uid }) => {
  const skinDark = shade(a.skin, -0.12);
  const oval = a.face === "oval";
  const open = level > 0.06;
  const mh = 8 + level * 22;
  const my = oval ? 166 : 160; // mouth line
  const browColor = a.hair === "bald" ? skinDark : a.hair_color;
  const thick = a.brows === "thick";
  return (
    <g>
      <rect x="106" y="170" width="38" height="44" rx="12" fill={skinDark} />
      <ellipse cx={oval ? 67 : 62} cy="120" rx="9" ry="15" fill={skinDark} />
      <ellipse cx={oval ? 183 : 188} cy="120" rx="9" ry="15" fill={skinDark} />
      <path d={HEAD[a.face]} fill={a.skin} />
      {a.beard ? (
        <path
          d={
            a.beard === "full"
              ? "M66 112 Q66 196 125 206 Q184 196 184 112 Q178 170 125 176 Q72 170 66 112 Z"
              : oval
                ? // boxed beard: jawline and chin, cheeks clear
                  "M72 122 L72 142 Q78 186 125 199 Q172 186 178 142 L178 122 Q177 152 167 168 Q153 184 136 188 Q125 184 114 188 Q97 184 83 168 Q73 152 72 122 Z M119 176 Q125 173 131 176 L129 184 Q125 186 121 184 Z"
                : "M70 140 Q76 192 125 196 Q174 192 180 140 Q168 178 125 180 Q82 178 70 140 Z"
          }
          fill={a.hair_color}
          opacity={a.beard === "stubble" ? 0.35 : a.beard === "short" ? 0.62 : 0.95}
        />
      ) : null}
      <Eye a={a} x={oval ? 103 : 100} blink={blink} id={`${uid}-l`} />
      <Eye a={a} x={oval ? 147 : 150} blink={blink} id={`${uid}-r`} />
      {/* brows: thick ones are filled shapes, heavier at the inner end */}
      {thick ? (
        <g fill={browColor} transform={`translate(0 ${-brow})`}>
          <path d="M82 95 Q98 83 119 91 L119 98 Q99 91 84 101 Z" />
          <path d="M168 95 Q152 83 131 91 L131 98 Q151 91 166 101 Z" />
        </g>
      ) : (
        <g stroke={browColor} strokeWidth={5} fill="none" strokeLinecap="round">
          <path d={`M86 ${92 - brow} Q100 ${84 - brow} 114 ${90 - brow}`} />
          <path d={`M136 ${90 - brow} Q150 ${84 - brow} 164 ${92 - brow}`} />
        </g>
      )}
      {a.glasses === "round" ? (
        <g fill="none" stroke="#1E293B" strokeWidth={4}>
          <circle cx="100" cy="112" r="19" />
          <circle cx="150" cy="112" r="19" />
          <path d="M119 110 Q125 105 131 110" />
        </g>
      ) : a.glasses === "square" ? (
        <g fill="none" stroke="#1E293B" strokeWidth={4}>
          <rect x="79" y="96" width="42" height="32" rx="8" />
          <rect x="129" y="96" width="42" height="32" rx="8" />
          <path d="M121 110 Q125 106 129 110" />
        </g>
      ) : null}
      {/* nose */}
      {oval ? (
        <g fill="none" stroke={skinDark} strokeWidth={3.5} strokeLinecap="round">
          <path d="M121 112 Q117 136 116 142" />
          <path d="M114 144 Q119 152 125 150 Q131 152 136 144" />
        </g>
      ) : (
        <path d="M125 120 Q119 140 127 142" stroke={skinDark} strokeWidth={4} fill="none" strokeLinecap="round" />
      )}
      {a.mustache ? (
        <path d={oval ? "M103 161 Q113 154 125 157 Q137 154 147 160 Q137 161 125 161 Q113 162 103 161 Z" : "M104 156 Q125 146 146 156 Q125 160 104 156 Z"} fill={a.hair_color} />
      ) : null}
      {/* mouth */}
      {open ? (
        <g>
          <ellipse cx="125" cy={my + 2 + mh / 3} rx={14 - level * 3} ry={mh / 2} fill="#4A1717" />
          <ellipse cx="125" cy={my + 2 + mh / 1.6} rx={7} ry={Math.max(1, mh / 5)} fill="#D46A6A" />
        </g>
      ) : a.expression === "smirk" ? (
        <path d={`M110 ${my + 4} Q124 ${my + 10} 141 ${my - 1}`} stroke="#5A2424" strokeWidth={4.5} fill="none" strokeLinecap="round" />
      ) : (
        <path d={`M108 ${my} Q125 ${my + 14} 142 ${my}`} stroke="#7A2E2E" strokeWidth={5} fill="none" strokeLinecap="round" />
      )}
      {!a.beard ? (
        <g fill="#F59E9E" opacity={0.14}>
          <circle cx="88" cy="146" r="9" />
          <circle cx="162" cy="146" r="9" />
        </g>
      ) : null}
    </g>
  );
};

const DEFAULTS: Required<Avatar> = {
  skin: "#C68863",
  hair: "short",
  hair_color: "#1F1A17",
  eyes: "#3B2A20",
  glasses: null as unknown as "round",
  beard: null as unknown as "short",
  mustache: false,
  brows: "normal",
  face: "round",
  eye_shape: "round",
  expression: "smile",
  headphones: false,
  outfit: "hoodie",
  outfit_color: null as unknown as string,
};

/**
 * One scene's worth of presenter. Rendered inside each scene's <Sequence>, so the frame is
 * scene-relative and the mouth follows that scene's narration. `first` adds the entrance and a wave.
 */
type Props = { spec: PresenterSpec; accent: string; first: boolean; last?: boolean; sceneStartFrame: number };

const Voiced: React.FC<Props & { src: string }> = ({ src, ...p }) => <Body {...p} level={useVoiceLevel(src)} />;

export const Presenter: React.FC<Props & { audioSrc?: string }> = ({ audioSrc, ...p }) =>
  audioSrc ? <Voiced {...p} src={audioSrc} /> : <Body {...p} level={0} />;

/** The presenter's real photo (a transparent cut-out): bobs and leans with the voice, ring pulses as they talk. */
const PhotoBody: React.FC<Props & { level: number }> = ({ spec, accent, first, last, sceneStartFrame, level }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const g = frame + sceneStartFrame;
  const enter = first ? spring({ frame, fps, config: { damping: 12, stiffness: 110 } }) : 1;
  const hop = last ? spring({ frame: frame - 6, fps, config: { damping: 8, stiffness: 160 } }) : 1;
  const tilt = Math.sin(g / 23) * 1.8 + Math.sin(g / 6) * level * 2.5;
  const bob = Math.sin(g / 16) * 3 - level * 6 - (last ? Math.sin(Math.min(1, hop) * Math.PI) * 14 : 0);
  const scale = 1 + level * 0.035;
  const tag = first ? interpolate(frame, [12, 22, fps * 3, fps * 3 + 10], [0, 1, 1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) : 0;
  const hi = first ? interpolate(frame, [10, 18, 50, 60], [0, 1, 1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) : 0;
  return (
    <div style={{ position: "absolute", left: SAFE.left - 18, top: TOP, width: PRESENTER_W, height: PRESENTER_H, transform: `translateY(${(1 - enter) * 340}px)` }}>
      <div
        style={{
          position: "absolute",
          left: 16,
          right: 16,
          bottom: 0,
          height: 236,
          borderRadius: "140px 140px 30px 30px",
          background: `radial-gradient(circle at 50% 35%, ${accent}66, ${colors.panel}F0 72%)`,
          border: `3px solid ${accent}`,
          boxShadow: `0 0 ${18 + level * 46}px ${accent}${level > 0.1 ? "AA" : "55"}`,
        }}
      />
      <div style={{ position: "absolute", left: 16, right: 16, bottom: 3, height: 340, overflow: "hidden", borderRadius: "0 0 28px 28px" }}>
        <Img
          src={spec.photo as string}
          style={{
            position: "absolute",
            left: -6,
            bottom: -14,
            width: PRESENTER_W - 20,
            transformOrigin: "50% 90%",
            transform: `translateY(${bob}px) rotate(${tilt}deg) scale(${scale})`,
          }}
        />
      </div>
      {/* voice bars: a small "speaking" cue beside the shoulder */}
      <div style={{ position: "absolute", right: 0, bottom: 26, display: "flex", gap: 4, alignItems: "flex-end", height: 40, opacity: level > 0.05 ? 1 : 0.25 }}>
        {[0, 1, 2, 3].map((k) => (
          <div key={k} style={{ width: 6, borderRadius: 3, background: accent, height: 8 + level * 30 * (0.6 + 0.4 * Math.abs(Math.sin(g / 3 + k * 1.7))) }} />
        ))}
      </div>
      {hi > 0 ? (
        <div style={{ position: "absolute", right: 6, top: 40, fontSize: 64, opacity: hi, transform: `rotate(${Math.sin(frame / 3) * 20}deg) scale(${hi})`, transformOrigin: "50% 80%" }}>
          👋
        </div>
      ) : null}
      {spec.name && tag > 0 ? (
        <div style={{ position: "absolute", left: 22, top: -10, opacity: tag, background: accent, color: colors.bg, fontWeight: 800, fontSize: 28, padding: "6px 16px", borderRadius: 999, whiteSpace: "nowrap" }}>
          {spec.name}
        </div>
      ) : null}
    </div>
  );
};

const Body: React.FC<Props & { level: number }> = (props) => (props.spec.photo ? <PhotoBody {...props} /> : <CartoonBody {...props} />);

const CartoonBody: React.FC<Props & { level: number }> = ({ spec, accent, first, last, sceneStartFrame, level }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const a = { ...DEFAULTS, ...(spec.avatar ?? {}) } as Required<Avatar>;
  const g = frame + sceneStartFrame; // reel-global frame, so idle motion is continuous across cuts

  const enter = first ? spring({ frame, fps, config: { damping: 13, stiffness: 120 } }) : 1;
  // Deterministic blinks: every ~3.4 s, a 5-frame close.
  const cycle = g % 102;
  const blink = cycle < 5 ? interpolate(cycle, [0, 2, 5], [1, 0.08, 1]) : 1;
  const sway = Math.sin(g / 21) * 1.6 + Math.sin(g / 7) * level * 2.2;
  const bob = Math.sin(g / 15) * 2 - level * 3;
  const brow = level * 4 + (Math.sin(g / 40) > 0.92 ? 3 : 0);
  const wave = first ? interpolate(frame, [8, 18, 46, 56], [0, 1, 1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) : 0;
  const waveAngle = Math.sin(frame / 3) * 18;
  // Wrap-up: both palms open, "and that's it" (the pose from the owner's photo).
  const ta = last ? interpolate(frame, [6, 16, 54, 66], [0, 1, 1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) }) : 0;
  const tag = first ? interpolate(frame, [12, 22, fps * 3, fps * 3 + 10], [0, 1, 1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) }) : 0;
  const outfit = a.outfit_color || accent;

  return (
    <div style={{ position: "absolute", left: SAFE.left - 18, top: TOP, width: PRESENTER_W, height: PRESENTER_H, transform: `translateY(${(1 - enter) * 320}px)` }}>
      <div
        style={{
          position: "absolute",
          left: 20,
          right: 20,
          bottom: 0,
          height: 200,
          borderRadius: "120px 120px 28px 28px",
          background: `radial-gradient(circle at 50% 40%, ${accent}55, ${colors.panel}EE 70%)`,
          border: `3px solid ${accent}88`,
        }}
      />
      <svg viewBox="0 0 250 290" width={PRESENTER_W} height={PRESENTER_H} style={{ position: "absolute", inset: 0, overflow: "visible" }}>
        <g transform={`translate(0 ${bob})`}>
          <Outfit a={a} color={outfit} />
          {wave > 0 ? (
            <g transform={`translate(214 ${232 - wave * 110}) rotate(${waveAngle})`} opacity={wave}>
              <rect x="-11" y="0" width="22" height={wave * 90} rx="11" fill={outfit} />
              <circle cx="0" cy="-6" r="17" fill={a.skin} />
              {[-12, -4, 4, 12].map((x) => (
                <rect key={x} x={x - 3} y="-30" width="6" height="18" rx="3" fill={a.skin} />
              ))}
            </g>
          ) : null}
          {ta > 0
            ? [-1, 1].map((side) => (
                <g key={side} transform={`translate(${125 + side * (92 + ta * 18)} ${262 - ta * 54}) rotate(${side * (40 - ta * 8)})`} opacity={ta}>
                  <rect x="-11" y="0" width="22" height={40 + ta * 30} rx="11" fill={outfit} />
                  <ellipse cx="0" cy="-6" rx="17" ry="15" fill={a.skin} />
                  {[-13, -5, 3, 11].map((x, k) => (
                    <rect key={x} x={x - 3} y={-30 + Math.abs(k - 1.5) * 3} width="6" height="18" rx="3" fill={a.skin} transform={`rotate(${(k - 1.5) * 9} ${x} -12)`} />
                  ))}
                  <rect x={side * 15 - 3} y="-14" width="6" height="14" rx="3" fill={a.skin} transform={`rotate(${side * -50} ${side * 15} -6)`} />
                </g>
              ))
            : null}
          <g transform={`rotate(${sway} 125 190)`}>
            <Hair a={a} layer="back" />
            <Face a={a} level={level} blink={blink} brow={brow} uid={`eye${sceneStartFrame}`} />
            <Hair a={a} layer="front" />
            {a.headphones ? (
              <g>
                <path d="M54 118 Q50 30 125 28 Q200 30 196 118" fill="none" stroke="#1C1C1E" strokeWidth={11} strokeLinecap="round" />
                <rect x="40" y="98" width="28" height="52" rx="13" fill="#1C1C1E" />
                <rect x="182" y="98" width="28" height="52" rx="13" fill="#1C1C1E" />
                <rect x="46" y="106" width="8" height="36" rx="4" fill="#3A3A3C" />
                <rect x="196" y="106" width="8" height="36" rx="4" fill="#3A3A3C" />
              </g>
            ) : null}
          </g>
        </g>
      </svg>
      {spec.name && tag > 0 ? (
        <div
          style={{
            position: "absolute",
            left: 22,
            top: -46,
            opacity: tag,
            transform: `translateY(${(1 - tag) * 12}px)`,
            background: accent,
            color: colors.bg,
            fontWeight: 800,
            fontSize: 28,
            padding: "6px 16px",
            borderRadius: 999,
            whiteSpace: "nowrap",
          }}
        >
          {spec.name}
        </div>
      ) : null}
    </div>
  );
};
