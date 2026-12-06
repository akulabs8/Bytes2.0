// Storyboard contract shared with the Python pipeline (pipeline/kb/schema.py).
// Keep the two in sync: the pipeline validates, the renderer trusts.

export type Caption = { text: string; startSec: number; endSec: number };

export type SceneAudio = { src: string; durationSec: number };

export type TitleHookData = {
  headline: string; // <= 8 words
  kicker?: string | null; // small label above the headline, e.g. "SYSTEM DESIGN"
};

export type CodeHighlight = {
  startLine: number; // 1-based, inclusive
  endLine: number;
  cue?: string | null; // narration word that triggers this highlight
  note?: string | null; // short callout shown next to the code
};

export type CodeSpotlightData = {
  language: string;
  filename?: string | null;
  code: string; // <= 12 lines
  highlights: CodeHighlight[];
};

export type NodeKind = "client" | "server" | "cache" | "database" | "queue" | "key" | "service";

export type FlowNode = { id: string; label: string; kind: NodeKind };
export type FlowEdge = { from: string; to: string; label?: string | null };
export type FlowPacket = { path: string[]; cue?: string | null; label?: string | null };

export type FlowDiagramData = {
  layout: "vertical" | "ring";
  nodes: FlowNode[]; // <= 5
  edges: FlowEdge[];
  packets: FlowPacket[];
};

export type Badge = "bottleneck" | "optimized" | "neutral";
export type Metric = { label: string; value: string };
export type ComparisonSide = { title: string; badge: Badge; points: string[]; metrics: Metric[] };

export type SplitComparisonData = { top: ComparisonSide; bottom: ComparisonSide };

export type TakeawayCardData = { takeaway: string; next?: string | null };

// ---------- v2 templates ----------

export type IconName =
  | "user" | "phone" | "tv" | "browser" | "server" | "database" | "cache" | "queue" | "cloud" | "llm" | "service"
  | "shield" | "chart" | "search" | "file" | "code" | "lock" | "globe" | "container" | "cpu" | "network" | "bell"
  | "graph" | "gateway" | "storage" | "clock" | "alert" | "check" | "video" | "image" | "book" | "tool";

export type ArchComponent = { id: string; label: string; icon: IconName; group?: string | null };
export type ArchLink = { from: string; to: string; label?: string | null; dashed?: boolean };
export type ArchStep = { focus: string[]; cue?: string | null; caption?: string | null };
export type ArchitectureData = { components: ArchComponent[]; links: ArchLink[]; steps: ArchStep[] };

export type PipelineStage = { label: string; detail?: string | null; icon: IconName; cue?: string | null };
export type PipelineData = { stages: PipelineStage[] };

export type SeqActor = { id: string; label: string; icon: IconName };
export type SeqMessage = { from: string; to: string; label: string; cue?: string | null; dashed?: boolean };
export type SequenceData = { actors: SeqActor[]; messages: SeqMessage[] };

export type Layer = { label: string; note?: string | null; cue?: string | null };
export type LayerStackData = { layers: Layer[] };

export type StatBar = { label: string; value: number; display: string };
export type StatData = { value: string; label: string; bars?: StatBar[] };

export type TimelineEvent = { time: string; label: string; cue?: string | null };
export type TimelineData = { events: TimelineEvent[] };

export type SeriesCardData = { part: number; total: number; series_title: string; heading: string; recap: string[] };

export type SceneBase = {
  id: string;
  narration: string;
  audio?: SceneAudio | null;
  captions?: Caption[] | null;
  source_quotes?: string[];
  voice?: string | null; // narration only; the renderer ignores it
};

export type Scene =
  | (SceneBase & { template: "title_hook"; data: TitleHookData })
  | (SceneBase & { template: "code_spotlight"; data: CodeSpotlightData })
  | (SceneBase & { template: "flow_diagram"; data: FlowDiagramData })
  | (SceneBase & { template: "split_comparison"; data: SplitComparisonData })
  | (SceneBase & { template: "takeaway_card"; data: TakeawayCardData })
  | (SceneBase & { template: "architecture"; data: ArchitectureData })
  | (SceneBase & { template: "pipeline"; data: PipelineData })
  | (SceneBase & { template: "sequence"; data: SequenceData })
  | (SceneBase & { template: "layer_stack"; data: LayerStackData })
  | (SceneBase & { template: "stat"; data: StatData })
  | (SceneBase & { template: "timeline"; data: TimelineData })
  | (SceneBase & { template: "series_card"; data: SeriesCardData });

export type SeriesInfo = { id: string; title: string; part: number; total: number };

/** Cartoon presenter drawn in code (Presenter.tsx). Mirrors Avatar/Presenter in schema.py. */
export type Avatar = {
  skin?: string;
  hair?: "short" | "sweep" | "medium" | "long" | "curly" | "bun" | "buzz" | "bald";
  hair_color?: string;
  eyes?: string;
  glasses?: "round" | "square" | null;
  beard?: "stubble" | "short" | "full" | null;
  mustache?: boolean;
  brows?: "normal" | "thick";
  face?: "round" | "oval";
  eye_shape?: "round" | "almond";
  expression?: "smile" | "smirk";
  headphones?: boolean;
  outfit?: "tee" | "hoodie" | "zip_hoodie" | "shirt" | "kurta";
  outfit_color?: string | null;
};
export type Presenter = { name?: string | null; avatar?: Avatar; photo?: string | null; voice?: string | null };

export type Storyboard = {
  version: 1;
  title: string;
  source: { label: string; url?: string | null };
  theme?: { accent?: string | null; watermark?: boolean | null; music?: string | null } | null;
  series?: SeriesInfo | null;
  voice?: string | null; // narration only, e.g. "kokoro:af_heart"
  presenter?: Presenter | null;
  scenes: Scene[];
};
