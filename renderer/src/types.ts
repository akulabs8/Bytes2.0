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

export type TakeawayCardData = { takeaway: string };

export type SceneBase = {
  id: string;
  narration: string;
  audio?: SceneAudio | null;
  captions?: Caption[] | null;
};

export type Scene =
  | (SceneBase & { template: "title_hook"; data: TitleHookData })
  | (SceneBase & { template: "code_spotlight"; data: CodeSpotlightData })
  | (SceneBase & { template: "flow_diagram"; data: FlowDiagramData })
  | (SceneBase & { template: "split_comparison"; data: SplitComparisonData })
  | (SceneBase & { template: "takeaway_card"; data: TakeawayCardData });

export type Storyboard = {
  version: 1;
  title: string;
  source: { label: string; url?: string | null };
  theme?: { accent?: string | null; watermark?: boolean | null } | null;
  scenes: Scene[];
};
