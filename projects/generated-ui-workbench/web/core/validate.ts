import { REGISTRY, type NodeType, type PropValue, type UiNode } from "./schema";
import { count } from "./tree";

export const MAX_NODES = 40;

export interface Issue {
  code: "unknown_component" | "unknown_prop" | "bad_value" | "bad_nesting" | "too_large" | "locked";
  message: string;
}

export function checkProp(type: NodeType, name: string, value: PropValue): Issue | undefined {
  const def = REGISTRY[type]?.props[name];
  if (!def) return { code: "unknown_prop", message: `${type} has no prop "${name}"` };
  if (def.kind === "enum" && !def.values!.includes(String(value))) {
    return {
      code: "bad_value",
      message: `"${value}" is not a design-system value for ${type}.${name}; allowed: ${def.values!.join(", ")}`,
    };
  }
  if (def.kind === "number" && (typeof value !== "number" || value < 1 || value > (def.max ?? 99))) {
    return { code: "bad_value", message: `${type}.${name} must be a number from 1 to ${def.max ?? 99}` };
  }
  if (def.kind === "string" && (typeof value !== "string" || /[<>]/.test(value) || value.length > 80)) {
    return { code: "bad_value", message: `${type}.${name} must be plain text up to 80 characters` };
  }
  return undefined;
}

export function validateSubtree(parent: NodeType, n: UiNode): Issue | undefined {
  if (!REGISTRY[n.type]) return { code: "unknown_component", message: `"${n.type}" is not in the component library` };
  if (!REGISTRY[parent].children.includes(n.type)) {
    return { code: "bad_nesting", message: `${n.type} cannot go inside ${parent}` };
  }
  for (const [k, v] of Object.entries(n.props)) {
    const bad = checkProp(n.type, k, v);
    if (bad) return bad;
  }
  for (const c of n.children) {
    const bad = validateSubtree(n.type, c);
    if (bad) return bad;
  }
  return undefined;
}

export function validateSize(root: UiNode): Issue | undefined {
  return count(root) > MAX_NODES ? { code: "too_large", message: `page would exceed ${MAX_NODES} components` } : undefined;
}
