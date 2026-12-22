import { z } from "zod";
import { COST, SPECS, connectError, type Graph, type Kind } from "./graph.ts";

const id = z.string().min(1).max(40);
const coord = z.number().finite().min(-5000).max(5000);
const kind = z.enum(["brief", "prompt", "image", "video", "audio", "mix"]);

export const opSchema = z.discriminatedUnion("type", [
  z.object({ type: z.literal("move"), id, x: coord, y: coord }),
  z.object({ type: z.literal("edit"), id, baseVersion: z.number().int(), text: z.string().max(300).optional(), model: z.string().max(40).optional() }),
  z.object({ type: z.literal("add"), id, kind, x: coord, y: coord }),
  z.object({ type: z.literal("remove"), id }),
  z.object({ type: z.literal("connect"), source: id, target: id }),
  z.object({ type: z.literal("disconnect"), edge: z.string().max(90) }),
]);
export type Op = z.infer<typeof opSchema>;

export const MAX_NODES = 30;

export class Rejected extends Error {}

export const newNode = (id: string, k: Kind, x: number, y: number, text = "") => ({
  id, kind: k, x, y, text, model: SPECS[k].models[0] ?? "", version: 1,
});

/* Moves are last-write-wins. Text and model edits must name the version they were typed against. */
export function applyOp(g: Graph, op: Op): Graph {
  const node = (nid: string) => {
    const n = g.nodes.find((n) => n.id === nid);
    if (!n) throw new Rejected("That node was removed by someone else.");
    return n;
  };
  const patch = (nid: string, p: object) => ({ ...g, nodes: g.nodes.map((n) => (n.id === nid ? { ...n, ...p } : n)) });
  switch (op.type) {
    case "move":
      node(op.id);
      return patch(op.id, { x: op.x, y: op.y });
    case "edit": {
      const n = node(op.id);
      if (op.baseVersion !== n.version)
        throw new Rejected(`Someone else changed this ${SPECS[n.kind].label} node first. Your edit was not saved; check theirs and try again.`);
      if (op.model !== undefined && !(SPECS[n.kind].models.includes(op.model) && op.model in COST))
        throw new Rejected("That model does not fit this node.");
      return patch(op.id, { text: op.text ?? n.text, model: op.model ?? n.model, version: n.version + 1 });
    }
    case "add":
      if (g.nodes.length >= MAX_NODES) throw new Rejected(`A canvas holds at most ${MAX_NODES} nodes.`);
      if (g.nodes.some((n) => n.id === op.id)) throw new Rejected("That node already exists.");
      return { ...g, nodes: [...g.nodes, newNode(op.id, op.kind, op.x, op.y)] };
    case "remove":
      node(op.id);
      return { nodes: g.nodes.filter((n) => n.id !== op.id), edges: g.edges.filter((e) => e.source !== op.id && e.target !== op.id) };
    case "connect": {
      const error = connectError(g, op.source, op.target);
      if (error) throw new Rejected(error);
      return { ...g, edges: [...g.edges, { id: `${op.source}>${op.target}`, source: op.source, target: op.target }] };
    }
    case "disconnect":
      return { ...g, edges: g.edges.filter((e) => e.id !== op.edge) };
  }
}

export function starterGraph(): Graph {
  const nodes = [
    newNode("brief", "brief", 0, 170, "A lighthouse keeper rows home through a night storm"),
    newNode("prompt", "prompt", 290, 170, "painterly, cold blue with one warm light"),
    newNode("image", "image", 580, 0, "wide shot, low horizon"),
    newNode("audio", "audio", 580, 340, "slow strings"),
    newNode("video", "video", 870, 0, "slow push in"),
    newNode("mix", "mix", 1160, 170),
  ];
  let g: Graph = { nodes, edges: [] };
  for (const [source, target] of [["brief", "prompt"], ["prompt", "image"], ["prompt", "audio"], ["image", "video"], ["prompt", "video"], ["video", "mix"], ["audio", "mix"]])
    g = applyOp(g, { type: "connect", source, target });
  return g;
}
