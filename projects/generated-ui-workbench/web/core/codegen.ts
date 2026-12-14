import type { UiNode } from "./schema";

export function toTsx(n: UiNode, depth = 0): string {
  const pad = "  ".repeat(depth);
  const props = Object.entries(n.props)
    .map(([k, v]) => (typeof v === "string" ? ` ${k}="${v}"` : ` ${k}={${v}}`))
    .join("");
  if (!n.children.length) return `${pad}<${n.type}${props} />`;
  return `${pad}<${n.type}${props}>\n${n.children.map((c) => toTsx(c, depth + 1)).join("\n")}\n${pad}</${n.type}>`;
}
