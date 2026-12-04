import React, { useEffect, useState } from "react";
import { api, Job, Platform, PublishStatus } from "./api";

const NAMES: Record<Platform, string> = { app: "KnowledgeBytes app", youtube: "YouTube Shorts", instagram: "Instagram Reels" };

/** Post the exported MP4. Shown once an export has finished. */
export const Publish: React.FC<{ job: Job; setJob: (j: Job) => void }> = ({ job, setJob }) => {
  const [status, setStatus] = useState<PublishStatus | null>(null);
  const [targets, setTargets] = useState<Platform[]>([]);
  const [title, setTitle] = useState(job.copy?.title ?? "");
  const [caption, setCaption] = useState(job.copy?.caption ?? "");
  const [privacy, setPrivacy] = useState("public");
  const [err, setErr] = useState<string | null>(null);

  const refresh = () => api.publishStatus().then(setStatus).catch((e) => setErr(String(e)));
  useEffect(() => {
    refresh();
    window.addEventListener("focus", refresh); // back from the Google consent tab
    return () => window.removeEventListener("focus", refresh);
  }, []);
  useEffect(() => {
    setTitle(job.copy?.title ?? "");
    setCaption(job.copy?.caption ?? "");
  }, [job.id, job.copy?.title, job.copy?.caption]);

  const posting = Object.values(job.publish ?? {}).some((p) => p?.state === "queued" || p?.state === "posting");
  useEffect(() => {
    if (!posting) return;
    const t = setInterval(() => api.get(job.id).then(setJob).catch((e) => setErr(String(e))), 1500);
    return () => clearInterval(t);
  }, [posting, job.id]);

  const ready: Record<Platform, boolean> = {
    app: !!status?.app.configured,
    youtube: !!status?.youtube.connected,
    instagram: !!status?.instagram.configured && !status?.instagram.error,
  };
  const toggle = (p: Platform) => setTargets((t) => (t.includes(p) ? t.filter((x) => x !== p) : [...t, p]));
  const post = async () => {
    setErr(null);
    try {
      setJob(await api.publish(job.id, { targets, title, caption, privacy }));
    } catch (e) {
      setErr(String(e));
    }
  };

  const account = (p: Platform) => {
    if (!status) return null;
    if (p === "app")
      return status.app.configured ? <span className="muted small">Supabase</span> : <span className="muted small">Set SUPABASE_URL / _SERVICE_ROLE_KEY</span>;
    if (p === "youtube") {
      const yt = status.youtube;
      if (!yt.configured) return <span className="muted small">Set YOUTUBE_CLIENT_ID / _SECRET</span>;
      if (!yt.connected)
        return (
          <a className="secondary" href="/api/publish/youtube/connect" target="_blank" rel="noreferrer">
            Connect
          </a>
        );
      return (
        <span className="muted small">
          {yt.channel ?? "connected"} ·{" "}
          <button className="link" onClick={() => api.disconnectYouTube().then(setStatus)}>
            disconnect
          </button>
        </span>
      );
    }
    const ig = status.instagram;
    if (!ig.configured) return <span className="muted small">Set IG_ACCESS_TOKEN</span>;
    if (ig.error) return <span className="error small" title={ig.error}>token problem</span>;
    return <span className="muted small">@{ig.username}</span>;
  };

  return (
    <div className="publish">
      <h3>Post</h3>
      {(["app", "youtube", "instagram"] as Platform[]).map((p) => {
        const res = job.publish?.[p];
        return (
          <div key={p} className="platform">
            <label className="toggle-left">
              <input type="checkbox" disabled={!ready[p] || posting} checked={targets.includes(p)} onChange={() => toggle(p)} />
              {NAMES[p]}
            </label>
            {account(p)}
            {res ? (
              <div className={`post-state ${res.state}`}>
                {res.state === "queued" ? "Queued…" : null}
                {res.state === "posting" ? (p === "instagram" ? "Uploading, then Instagram processes it…" : p === "app" ? "Uploading to the app…" : "Uploading…") : null}
                {res.state === "done" ? (
                  p === "app" ? (
                    "Live in the app: pull to refresh the Reels tab"
                  ) : res.url ? (
                    <a href={res.url} target="_blank" rel="noreferrer">
                      Posted ↗{res.privacy && res.privacy !== "public" ? ` (${res.privacy})` : ""}
                    </a>
                  ) : (
                    "Posted"
                  )
                ) : null}
                {res.state === "error" ? res.error : null}
              </div>
            ) : null}
          </div>
        );
      })}
      {targets.includes("youtube") ? (
        <>
          <label className="field">
            <span>YouTube title (#Shorts is added)</span>
            <input value={title} maxLength={100} onChange={(e) => setTitle(e.target.value)} />
          </label>
          <label className="field">
            <span>YouTube visibility</span>
            <select value={privacy} onChange={(e) => setPrivacy(e.target.value)}>
              <option value="public">Public</option>
              <option value="unlisted">Unlisted</option>
              <option value="private">Private</option>
            </select>
          </label>
        </>
      ) : null}
      <label className="field">
        <span>Caption / description</span>
        <textarea rows={5} value={caption} maxLength={2200} onChange={(e) => setCaption(e.target.value)} />
      </label>
      <button className="primary" disabled={!targets.length || posting || !caption.trim()} onClick={post}>
        {posting ? "Posting…" : `Post to ${targets.map((t) => NAMES[t].split(" ")[0]).join(" + ") || "…"}`}
      </button>
      {err ? <div className="error">{err}</div> : null}
    </div>
  );
};
