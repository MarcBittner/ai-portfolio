import type { PropValue, UiNode } from "./schema";
import { find, update } from "./tree";
import { checkProp, validateSize, validateSubtree, type Issue } from "./validate";

export type Op =
  | { kind: "insert"; parentId: string; node: UiNode }
  | { kind: "set"; id: string; prop: string; value: PropValue };

export interface Applied {
  page: UiNode;
  blocked?: Issue;
}

export function applyOp(page: UiNode, op: Op): Applied {
  if (op.kind === "insert") {
    const parent = find(page, op.parentId);
    if (!parent) return { page, blocked: { code: "bad_nesting", message: `no component ${op.parentId}` } };
    const bad = validateSubtree(parent.type, op.node);
    if (bad) return { page, blocked: bad };
    const next = update(page, op.parentId, (p) => ({ ...p, children: [...p.children, op.node] }));
    const big = validateSize(next);
    return big ? { page, blocked: big } : { page: next };
  }
  const target = find(page, op.id);
  if (!target) return { page, blocked: { code: "bad_nesting", message: `no component ${op.id}` } };
  const bad = checkProp(target.type, op.prop, op.value);
  if (bad) return { page, blocked: bad };
  return { page: update(page, op.id, (n) => ({ ...n, props: { ...n.props, [op.prop]: op.value } })) };
}
