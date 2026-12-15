import type { UiNode } from "./schema";

export function find(root: UiNode, id: string): UiNode | undefined {
  if (root.id === id) return root;
  for (const c of root.children) {
    const hit = find(c, id);
    if (hit) return hit;
  }
  return undefined;
}

export function findFirst(root: UiNode, type: UiNode["type"]): UiNode | undefined {
  if (root.type === type) return root;
  for (const c of root.children) {
    const hit = findFirst(c, type);
    if (hit) return hit;
  }
  return undefined;
}

export function walk(root: UiNode, visit: (n: UiNode, parent?: UiNode) => void, parent?: UiNode): void {
  visit(root, parent);
  for (const c of root.children) walk(c, visit, root);
}

export function count(root: UiNode): number {
  let n = 0;
  walk(root, () => (n += 1));
  return n;
}

export function nextId(root: UiNode): () => string {
  let max = 0;
  walk(root, (n) => {
    const m = /^n(\d+)$/.exec(n.id);
    if (m) max = Math.max(max, Number(m[1]));
  });
  return () => `n${++max}`;
}

export function update(root: UiNode, id: string, fn: (n: UiNode) => UiNode): UiNode {
  if (root.id === id) return fn(root);
  return { ...root, children: root.children.map((c) => update(c, id, fn)) };
}
