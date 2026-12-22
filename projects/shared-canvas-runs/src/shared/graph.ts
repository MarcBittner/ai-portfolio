export type Kind = "brief" | "prompt" | "image" | "video" | "audio" | "mix";
export type CanvasNode = { id: string; kind: Kind; x: number; y: number; text: string; model: string; version: number };
export type Edge = { id: string; source: string; target: string };
export type Graph = { nodes: CanvasNode[]; edges: Edge[] };

export type Media = "text" | "image" | "video" | "audio";
export type NodeSpec = { label: string; inputs: Media[]; output: Media; models: string[]; field?: string };

export const SPECS: Record<Kind, NodeSpec> = {
  brief: { label: "Brief", inputs: [], output: "text", models: [], field: "What the shot is about" },
  prompt: { label: "Prompt writer", inputs: ["text"], output: "text", models: ["scribe-small", "scribe-large"], field: "Style note" },
  image: { label: "Image", inputs: ["text"], output: "image", models: ["sketch-1", "sketch-2-hd"], field: "Look" },
  video: { label: "Video", inputs: ["image", "text"], output: "video", models: ["motion-1"], field: "Camera move" },
  audio: { label: "Music", inputs: ["text"], output: "audio", models: ["score-1"], field: "Mood" },
  mix: { label: "Final cut", inputs: ["video", "audio"], output: "video", models: ["editor-1"] },
};

export const COST: Record<string, number> = {
  "scribe-small": 1, "scribe-large": 3, "sketch-1": 8, "sketch-2-hd": 20, "motion-1": 60, "score-1": 15, "editor-1": 5,
};

export const inputsOf = (g: Graph, id: string): CanvasNode[] =>
  g.edges.filter((e) => e.target === id).map((e) => g.nodes.find((n) => n.id === e.source)!).sort((a, b) => a.id.localeCompare(b.id));

export function connectError(g: Graph, source: string, target: string): string | null {
  const s = g.nodes.find((n) => n.id === source);
  const t = g.nodes.find((n) => n.id === target);
  if (!s || !t) return "That node no longer exists.";
  if (!SPECS[t.kind].inputs.includes(SPECS[s.kind].output)) return `${SPECS[t.kind].label} cannot take ${SPECS[s.kind].output} input.`;
  if (g.edges.some((e) => e.source === source && e.target === target)) return "Those nodes are already connected.";
  const seen = new Set<string>();
  const stack = [target];
  while (stack.length) {
    const id = stack.pop()!;
    if (id === source) return "That connection would make a loop.";
    if (seen.has(id)) continue;
    seen.add(id);
    for (const e of g.edges) if (e.source === id) stack.push(e.target);
  }
  return null;
}
