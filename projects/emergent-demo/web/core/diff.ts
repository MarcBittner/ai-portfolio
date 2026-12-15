import type { PropValue, UiNode } from "./schema";

export interface NodeChange {
  id: string;
  type: string;
  kind: "added" | "removed" | "changed";
  detail: string;
}

function flat(root: UiNode, into = new Map<string, UiNode>()): Map<string, UiNode> {
  into.set(root.id, root);
  for (const c of root.children) flat(c, into);
  return into;
}

const show = (v: PropValue | undefined) => (v === undefined ? "unset" : JSON.stringify(v));

export function diffTrees(a: UiNode, b: UiNode): NodeChange[] {
  const left = flat(a);
  const right = flat(b);
  const out: NodeChange[] = [];
  for (const [id, n] of right) {
    const before = left.get(id);
    if (!before) {
      out.push({ id, type: n.type, kind: "added", detail: "added" });
      continue;
    }
    const keys = new Set([...Object.keys(before.props), ...Object.keys(n.props)]);
    const props = [...keys].filter((k) => before.props[k] !== n.props[k]).map((k) => `${k}: ${show(before.props[k])} to ${show(n.props[k])}`);
    if (props.length) out.push({ id, type: n.type, kind: "changed", detail: props.join("; ") });
  }
  for (const [id, n] of left) if (!right.has(id)) out.push({ id, type: n.type, kind: "removed", detail: "removed" });
  return out;
}
