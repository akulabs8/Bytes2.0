import React, { useEffect, useMemo, useRef, useState } from "react";
import { Player } from "@remotion/player";
import { Reel } from "../../src/Reel";
import { totalFrames } from "../../src/timing";
import { FPS, HEIGHT, WIDTH } from "../../src/theme";
import type { Scene, Storyboard } from "../../src/types";
import { api, Job, withAudioUrls } from "./api";
import { SceneEditor } from "./SceneEditor";
import { Publish } from "./Publish";

const ACCENTS = ["#38BDF8", "#22C55E", "#A78BFA", "#F97316", "#F43F5E"];

const STAGE_LABEL: Record<string, string> = {
  ingest: "Read source",
  direct: "Claude writes the storyboard",
  verify: "Verify every quote",
  narrate: "Record voiceover",
  ready: "Preview & export",
};

const Steps: React.FC<{ job: Job }> = ({ job }) => {
  const cur = job.stages.indexOf(job.stage);
  return (
    <ol className="steps">
      {job.stages.map((s, i) => {
        const state =
          job.status === "error" && i === cur ? "error" : i < cur || (s === "ready" && !!job.storyboard && job.status !== "running" && job.status !== "error") ? "done" : i === cur ? "active" : "todo";
        const lines = job.log.filter((l) => l.stage === s);
        return (
          <li key={s} className={`step ${state}`}>
            <div className="dot">{state === "done" ? "✓" : state === "error" ? "!" : i + 1}</div>
            <div>
              <div className="step-title">{STAGE_LABEL[s]}</div>
              {lines.length ? <div className="step-msg">{lines[lines.length - 1].msg}</div> : null}
            </div>
          </li>
        );
      })}
    </ol>
  );
};

const VOICE_NAMES: Record<string, string> = {
  "chatterbox:expressive": "Expressive (Chatterbox)",
  "kokoro:af_heart": "Heart (Kokoro)",
  "kokoro:am_michael": "Michael (Kokoro)",
  "kokoro:bm_george": "George (Kokoro)",
};
const voiceLabel = (v: string) => VOICE_NAMES[v] ?? v;

export const App: React.FC = () => {
  const [source, setSource] = useState("");
  const [focus, setFocus] = useState("");
  const [accent, setAccent] = useState(ACCENTS[0]);
  const [watermark, setWatermark] = useState(false);
  const [voice, setVoice] = useState("");
  const [presenter, setPresenter] = useState(true);
  const [voices, setVoices] = useState<{ pool: string[]; mine: string[]; presenter: boolean }>({ pool: [], mine: [], presenter: false });
  const [job, setJob] = useState<Job | null>(null);
  const [draft, setDraft] = useState<Storyboard | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [startedAt, setStartedAt] = useState<number>(0);
  const [now, setNow] = useState(Date.now());
  const seenStoryboard = useRef<string>("");

  useEffect(() => {
    api.voices().then(setVoices).catch(() => undefined);
  }, []);

  // Poll while the backend is working.
  useEffect(() => {
    if (!job || (job.status !== "running" && job.status !== "rendering")) return;
    const t = setInterval(async () => {
      try {
        setJob(await api.get(job.id));
      } catch (e) {
        setErr(String(e));
      }
      setNow(Date.now());
    }, 600);
    return () => clearInterval(t);
  }, [job?.id, job?.status]);

  // Load the storyboard into the editor whenever the backend produces a new version.
  useEffect(() => {
    if (!job?.storyboard || job.status === "running") return;
    const key = JSON.stringify(job.storyboard);
    if (key !== seenStoryboard.current) {
      seenStoryboard.current = key;
      setDraft(job.storyboard);
    }
  }, [job]);

  const start = async (body: Record<string, unknown>) => {
    setErr(null);
    setDraft(null);
    seenStoryboard.current = "";
    setStartedAt(Date.now());
    try {
      const { id } = await api.create({ accent, watermark, voice: voice || null, presenter, ...body });
      setJob(await api.get(id));
    } catch (e) {
      setErr(String(e));
    }
  };

  const generate = () => {
    if (!source.trim()) return;
    const s = source.trim();
    void start({ source: s, focus: focus || null });
  };
  const trySample = async () => {
    const sb = await api.sample("consistent-hashing");
    void start({ storyboard: sb });
  };

  const saved = job?.storyboard ?? null;
  const dirty = !!draft && !!saved && JSON.stringify(draft) !== JSON.stringify(saved);
  const voiceDirty = (s: Scene) => {
    const prev = saved?.scenes.find((x) => x.id === s.id);
    return !!prev && prev.narration.trim() !== s.narration.trim();
  };

  const applyEdits = async () => {
    if (!job || !draft) return;
    setBusy(true);
    try {
      setJob(await api.save(job.id, draft));
    } catch (e) {
      setErr(String(e));
    } finally {
      setBusy(false);
    }
  };

  const exportMp4 = async () => {
    if (!job || !draft) return;
    setBusy(true);
    try {
      if (dirty) await api.save(job.id, draft);
      setJob(await api.render(job.id));
    } catch (e) {
      setErr(String(e));
    } finally {
      setBusy(false);
    }
  };

  const preview = useMemo(() => (draft && job ? withAudioUrls(draft, job.id) : null), [draft, job?.id]);
  const frames = preview ? Math.max(1, totalFrames(preview)) : 1;
  const r = job?.render ?? {};
  const renderPct =
    r.phase === "render" && r.total ? (r.done! / r.total) * 90 : r.phase === "encode" && r.total ? 90 + (r.done! / r.total) * 10 : r.phase === "done" ? 100 : 0;
  const elapsed = job && job.status === "running" ? Math.round((now - startedAt) / 1000) : null;

  return (
    <div className="app">
      <header>
        <div className="logo">
          <span className="logo-mark">▶</span> KnowledgeBytes <span className="muted">Studio</span>
        </div>
        <div className="muted small">Technical writing → source-grounded vertical explainers</div>
      </header>

      <main>
        <section className="col left">
          <div className="card">
            <h2>1. Source</h2>
            <textarea
              className="source"
              rows={3}
              placeholder="Paste a blog URL, or the technical text itself…"
              value={source}
              onChange={(e) => setSource(e.target.value)}
            />
            <input placeholder="Focus (optional), e.g. consistent hashing" value={focus} onChange={(e) => setFocus(e.target.value)} />
            <div className="row">
              <div className="swatches">
                {ACCENTS.map((c) => (
                  <button key={c} className={`swatch ${c === accent ? "on" : ""}`} style={{ background: c }} onClick={() => setAccent(c)} aria-label={c} />
                ))}
              </div>
              <label className="toggle">
                <input type="checkbox" checked={watermark} onChange={(e) => setWatermark(e.target.checked)} /> Free-tier watermark
              </label>
            </div>
            <div className="row">
              <select value={voice} onChange={(e) => setVoice(e.target.value)} aria-label="Voice">
                <option value="">Voice: auto (rotates)</option>
                {voices.pool.map((v) => (
                  <option key={v} value={v}>
                    {voiceLabel(v)}
                  </option>
                ))}
                {voices.mine.map((v) => (
                  <option key={v} value={v}>
                    My voice ({v.split(":")[1]})
                  </option>
                ))}
              </select>
              {voices.presenter ? (
                <label className="toggle">
                  <input type="checkbox" checked={presenter} onChange={(e) => setPresenter(e.target.checked)} /> Cartoon presenter
                </label>
              ) : null}
            </div>
            <button className="primary" disabled={!source.trim() || job?.status === "running"} onClick={generate}>
              {job?.status === "running" ? "Generating…" : "Generate reel"}
            </button>
            <button className="link" onClick={trySample} disabled={job?.status === "running"}>
              or load the sample storyboard (no API call)
            </button>
          </div>

          {job ? (
            <div className="card">
              <div className="row between">
                <h2>2. Pipeline</h2>
                {elapsed !== null ? <span className="muted small">{elapsed}s</span> : null}
              </div>
              <Steps job={job} />
              <div className="chips">
                {job.stats.usd !== undefined ? <span className="chip">Claude ${job.stats.usd.toFixed(3)}</span> : null}
                {job.stats.output_tokens !== undefined ? (
                  <span className="chip">
                    {(job.stats.input_tokens ?? 0).toLocaleString()} in / {job.stats.output_tokens.toLocaleString()} out tokens
                  </span>
                ) : null}
                {job.verify.checked ? (
                  <span className={`chip ${job.verify.found === job.verify.checked ? "good" : "warn"}`}>
                    {job.verify.found}/{job.verify.checked} quotes verified
                  </span>
                ) : null}
                {job.stats.audio_sec ? <span className="chip">{Math.round(job.stats.audio_sec)}s reel</span> : null}
              </div>
              {job.error ? <div className="error">{job.error}</div> : null}
            </div>
          ) : null}
          {err ? <div className="error">{err}</div> : null}
        </section>

        <section className="col middle">
          <div className="card grow">
            <div className="row between">
              <h2>3. Storyboard</h2>
              {draft ? (
                <button className="secondary" disabled={!dirty || busy} onClick={applyEdits}>
                  {busy ? "Saving…" : dirty ? "Apply edits & re-voice" : "No changes"}
                </button>
              ) : null}
            </div>
            {draft ? (
              <>
                <div className="sb-title">{draft.title}</div>
                <div className="scenes">
                  {draft.scenes.map((s, i) => (
                    <SceneEditor
                      key={s.id}
                      scene={s}
                      index={i}
                      dirtyVoice={voiceDirty(s)}
                      onChange={(ns) => setDraft({ ...draft, scenes: draft.scenes.map((x) => (x.id === ns.id ? ns : x)) })}
                    />
                  ))}
                </div>
              </>
            ) : (
              <div className="empty">The storyboard appears here. Every field is editable, and the preview updates as you type.</div>
            )}
          </div>
        </section>

        <section className="col right">
          <div className="card">
            <h2>4. Preview</h2>
            <div className="phone">
              {preview ? (
                <Player
                  key={job?.id}
                  initialFrame={Math.min(45, frames - 1)}
                  component={Reel}
                  inputProps={{ storyboard: preview }}
                  durationInFrames={frames}
                  fps={FPS}
                  compositionWidth={WIDTH}
                  compositionHeight={HEIGHT}
                  style={{ width: "100%", height: "100%" }}
                  controls
                  acknowledgeRemotionLicense
                />
              ) : (
                <div className="phone-empty">9:16 preview</div>
              )}
            </div>
            <button className="primary" disabled={!draft || job?.status === "rendering" || job?.status === "running" || busy} onClick={exportMp4}>
              {job?.status === "rendering" ? "Exporting…" : "Export MP4"}
            </button>
            {job?.status === "rendering" || r.phase === "done" || r.phase === "error" ? (
              <div className="export">
                <div className="bar">
                  <div style={{ width: `${renderPct}%` }} />
                </div>
                <div className="muted small">
                  {r.phase === "render" ? `Rendering frame ${r.done}/${r.total}` : null}
                  {r.phase === "encode" ? "Encoding…" : null}
                  {r.phase === "starting" ? "Starting renderer…" : null}
                  {r.phase === "done" ? `Done in ${r.seconds}s` : null}
                  {r.phase === "error" ? r.error : null}
                </div>
                {r.phase === "done" && r.url ? (
                  <a className="primary download" href={r.url} download="knowledgebytes-reel.mp4">
                    ⬇ Download MP4
                  </a>
                ) : null}
              </div>
            ) : null}
            {job && job.status === "done" && r.phase === "done" ? <Publish job={job} setJob={setJob} /> : null}
          </div>
        </section>
      </main>
    </div>
  );
};
