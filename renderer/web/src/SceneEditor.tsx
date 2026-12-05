import React from "react";
import type { Scene } from "../../src/types";

type Props = {
  scene: Scene;
  index: number;
  dirtyVoice: boolean;
  onChange: (s: Scene) => void;
};

const label: Record<Scene["template"], string> = {
  title_hook: "Hook",
  code_spotlight: "Code",
  flow_diagram: "Diagram",
  split_comparison: "Comparison",
  takeaway_card: "Takeaway",
  architecture: "Architecture",
  pipeline: "Pipeline",
  sequence: "Sequence",
  layer_stack: "Layers",
  stat: "Stat",
  timeline: "Timeline",
  series_card: "Series",
};

/** Raw JSON editing for templates without a dedicated form; applies only when the JSON parses. */
const JsonField: React.FC<{ value: unknown; onChange: (v: Record<string, unknown>) => void }> = ({ value, onChange }) => {
  const [text, setText] = React.useState(JSON.stringify(value, null, 2));
  const [bad, setBad] = React.useState(false);
  return (
    <label className="field">
      <span>On-screen data (JSON){bad ? " · not valid JSON yet" : ""}</span>
      <textarea
        className="mono"
        rows={10}
        value={text}
        onChange={(e) => {
          setText(e.target.value);
          try {
            onChange(JSON.parse(e.target.value));
            setBad(false);
          } catch {
            setBad(true);
          }
        }}
      />
    </label>
  );
};

const Field: React.FC<{
  name: string;
  value: string;
  onChange: (v: string) => void;
  mono?: boolean;
  rows?: number;
}> = ({ name, value, onChange, mono, rows }) => (
  <label className="field">
    <span>{name}</span>
    {rows ? (
      <textarea className={mono ? "mono" : ""} rows={rows} value={value} onChange={(e) => onChange(e.target.value)} />
    ) : (
      <input value={value} onChange={(e) => onChange(e.target.value)} />
    )}
  </label>
);

/** Edits the on-screen text of one scene. Visual edits preview instantly; narration edits need re-voicing. */
export const SceneEditor: React.FC<Props> = ({ scene, index, dirtyVoice, onChange }) => {
  const setData = (patch: Record<string, unknown>) => onChange({ ...scene, data: { ...scene.data, ...patch } } as Scene);

  let fields: React.ReactNode = null;
  switch (scene.template) {
    case "title_hook":
      fields = (
        <>
          <Field name="Headline" value={scene.data.headline} onChange={(v) => setData({ headline: v })} />
          <Field name="Kicker" value={scene.data.kicker ?? ""} onChange={(v) => setData({ kicker: v || null })} />
        </>
      );
      break;
    case "code_spotlight":
      fields = (
        <>
          <Field name="Code" mono rows={Math.min(10, scene.data.code.split("\n").length + 1)} value={scene.data.code} onChange={(v) => setData({ code: v })} />
          {scene.data.highlights.map((h, i) => (
            <Field
              key={i}
              name={`Note · lines ${h.startLine}-${h.endLine}`}
              value={h.note ?? ""}
              onChange={(v) =>
                setData({ highlights: scene.data.highlights.map((x, j) => (j === i ? { ...x, note: v || null } : x)) })
              }
            />
          ))}
        </>
      );
      break;
    case "flow_diagram":
      fields = (
        <div className="grid2">
          {scene.data.nodes.map((n, i) => (
            <Field
              key={n.id}
              name={`Node ${i + 1}`}
              value={n.label}
              onChange={(v) => setData({ nodes: scene.data.nodes.map((x, j) => (j === i ? { ...x, label: v } : x)) })}
            />
          ))}
        </div>
      );
      break;
    case "split_comparison": {
      const side = (key: "top" | "bottom") => {
        const s = scene.data[key];
        const set = (patch: Record<string, unknown>) => setData({ [key]: { ...s, ...patch } });
        return (
          <div className="side" key={key}>
            <Field name={key === "top" ? "Top title" : "Bottom title"} value={s.title} onChange={(v) => set({ title: v })} />
            <Field name="Points (one per line)" rows={2} value={s.points.join("\n")} onChange={(v) => set({ points: v.split("\n") })} />
            {s.metrics.map((m, i) => (
              <Field
                key={i}
                name={m.label}
                value={m.value}
                onChange={(v) => set({ metrics: s.metrics.map((x, j) => (j === i ? { ...x, value: v } : x)) })}
              />
            ))}
          </div>
        );
      };
      fields = <div className="grid2">{side("top")}{side("bottom")}</div>;
      break;
    }
    case "takeaway_card":
      fields = (
        <>
          <Field name="Takeaway" rows={2} value={scene.data.takeaway} onChange={(v) => setData({ takeaway: v })} />
          {scene.data.next != null ? <Field name="Next part teaser" value={scene.data.next} onChange={(v) => setData({ next: v })} /> : null}
        </>
      );
      break;
    default:
      fields = <JsonField key={scene.id} value={scene.data} onChange={(v) => onChange({ ...scene, data: v } as Scene)} />;
  }

  return (
    <div className="scene">
      <div className="scene-head">
        <span className="num">{index + 1}</span>
        <span className={`tpl tpl-${scene.template}`}>{label[scene.template]}</span>
        {scene.audio ? <span className="muted">{scene.audio.durationSec.toFixed(1)}s</span> : null}
        {dirtyVoice ? <span className="pill warn">needs re-voice</span> : null}
      </div>
      <Field name="Narration" rows={3} value={scene.narration} onChange={(v) => onChange({ ...scene, narration: v })} />
      {fields}
    </div>
  );
};
