import type { UiNode } from "./schema";

export const BRIDGE_VERSION = 1;

export type ToPreview = { v: 1; type: "render"; rev: number; tree: UiNode; fresh: string[] };
export type FromPreview =
  | { v: 1; type: "ready" }
  | { v: 1; type: "rendered"; rev: number; nodes: number; domRows: number; ms: number }
  | { v: 1; type: "select"; id: string };

const isObj = (x: unknown): x is Record<string, unknown> => typeof x === "object" && x !== null && !Array.isArray(x);

export function isUiNode(x: unknown, depth = 0): x is UiNode {
  if (!isObj(x) || depth > 12) return false;
  if (typeof x.id !== "string" || typeof x.type !== "string" || !isObj(x.props) || !Array.isArray(x.children)) return false;
  if (!Object.values(x.props).every((v) => ["string", "number", "boolean"].includes(typeof v))) return false;
  return x.children.every((c) => isUiNode(c, depth + 1));
}

export function parseToPreview(data: unknown): ToPreview | null {
  if (!isObj(data) || data.v !== BRIDGE_VERSION || data.type !== "render") return null;
  if (typeof data.rev !== "number" || !isUiNode(data.tree)) return null;
  if (!Array.isArray(data.fresh) || !data.fresh.every((f) => typeof f === "string")) return null;
  return { v: 1, type: "render", rev: data.rev, tree: data.tree, fresh: data.fresh as string[] };
}

export function parseFromPreview(data: unknown): FromPreview | null {
  if (!isObj(data) || data.v !== BRIDGE_VERSION) return null;
  if (data.type === "ready") return { v: 1, type: "ready" };
  if (data.type === "select" && typeof data.id === "string") return { v: 1, type: "select", id: data.id };
  if (
    data.type === "rendered" &&
    typeof data.rev === "number" &&
    typeof data.nodes === "number" &&
    typeof data.domRows === "number" &&
    typeof data.ms === "number"
  ) {
    return { v: 1, type: "rendered", rev: data.rev, nodes: data.nodes, domRows: data.domRows, ms: data.ms };
  }
  return null;
}
