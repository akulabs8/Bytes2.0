import type { Storyboard } from "../../src/types";

export type LogLine = { t: number; stage: string; msg: string };
export type RenderState = { phase?: string; done?: number; total?: number; seconds?: number; url?: string; error?: string };
export type Job = {
  id: string;
  status: "running" | "ready" | "rendering" | "done" | "error";
  stage: string;
  stages: string[];
  log: LogLine[];
  stats: { input_tokens?: number; output_tokens?: number; usd?: number; direct_sec?: number; audio_sec?: number };
  verify: { checked?: number; found?: number; issues?: string[] };
  error: string | null;
  render: RenderState;
  storyboard: Storyboard | null;
  publish: Partial<Record<Platform, PostState>>;
  copy: { title: string; caption: string } | null;
};

export type Platform = "app" | "youtube" | "instagram";
export type PostState = { state: "queued" | "posting" | "done" | "error"; url?: string | null; privacy?: string; error?: string };
export type PublishStatus = {
  app: { configured: boolean };
  youtube: { configured: boolean; connected: boolean; channel?: string | null };
  instagram: { configured: boolean; username?: string | null; error?: string };
};

const json = async <T,>(r: Response): Promise<T> => {
  if (!r.ok) throw new Error((await r.text()) || r.statusText);
  return r.json();
};

export const api = {
  create: (body: Record<string, unknown>) =>
    fetch("/api/jobs", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) }).then(
      (r) => json<{ id: string }>(r),
    ),
  get: (id: string) => fetch(`/api/jobs/${id}`).then((r) => json<Job>(r)),
  save: (id: string, sb: Storyboard) =>
    fetch(`/api/jobs/${id}/storyboard`, {
      method: "PUT",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(sb),
    }).then((r) => json<Job>(r)),
  render: (id: string) => fetch(`/api/jobs/${id}/render`, { method: "POST" }).then((r) => json<Job>(r)),
  publishStatus: () => fetch("/api/publish/status").then((r) => json<PublishStatus>(r)),
  disconnectYouTube: () => fetch("/api/publish/youtube/disconnect", { method: "POST" }).then((r) => json<PublishStatus>(r)),
  publish: (id: string, body: { targets: Platform[]; title: string; caption: string; privacy: string }) =>
    fetch(`/api/jobs/${id}/publish`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(body),
    }).then((r) => json<Job>(r)),
  voices: () => fetch("/api/voices").then((r) => json<{ pool: string[]; mine: string[]; presenter: boolean }>(r)),
  sample: (name: string) => fetch(`/api/samples/${name}`).then((r) => json<Storyboard>(r)),
};

/** Point scene audio at the job's file endpoint so the in-browser preview can play it. */
export const withAudioUrls = (sb: Storyboard, jobId: string): Storyboard => ({
  ...sb,
  presenter: sb.presenter?.photo && !sb.presenter.photo.startsWith("/") ? { ...sb.presenter, photo: `/api/jobs/${jobId}/files/${sb.presenter.photo}` } : sb.presenter,
  theme: sb.theme?.music && !sb.theme.music.startsWith("/") ? { ...sb.theme, music: `/api/jobs/${jobId}/files/${sb.theme.music}?d=${Math.round(sb.scenes.reduce((n, s) => n + (s.audio?.durationSec ?? 0), 0))}` } : sb.theme,
  scenes: sb.scenes.map((s) =>
    s.audio && !s.audio.src.startsWith("/") ? { ...s, audio: { ...s.audio, src: `/api/jobs/${jobId}/files/${s.audio.src}` } } : s,
  ),
});
