import { COMPONENTS, TOKENS, type Component } from "./registry.js";

export interface FigmaNode {
  id: string;
  type: "FRAME" | "INSTANCE" | "TEXT" | "RECTANGLE";
  name: string;
  componentName?: string;
  properties?: Record<string, string | boolean>;
  fill?: string;
  characters?: string;
  children?: FigmaNode[];
}

export interface Finding {
  node: string;
  kind: "unmapped" | "deprecated" | "bad-prop" | "token-drift";
  message: string;
  fix?: string;
}

export interface MapResult {
  jsx: string;
  findings: Finding[];
  mapped: number;
  total: number;
}

const hex = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
const dist = (a: string, b: string) => {
  const [x, y] = [hex(a), hex(b)];
  return Math.hypot(x[0] - y[0], x[1] - y[1], x[2] - y[2]);
};

export function nearestToken(color: string): { token: string; distance: number } {
  let best = { token: "", distance: Infinity };
  for (const [t, v] of Object.entries(TOKENS)) {
    if (!v.startsWith("#")) continue;
    const d = dist(color.toLowerCase(), v);
    if (d < best.distance) best = { token: t, distance: Math.round(d) };
  }
  return best;
}

export function findComponent(name: string, components: Component[] = COMPONENTS): Component | undefined {
  const base = name.split("/")[0].trim().toLowerCase();
  return components.find((c) => c.name.toLowerCase() === base || c.figma?.some((f) => f.toLowerCase() === base));
}

const attr = (k: string, v: string | boolean) => (v === true ? k : `${k}=${typeof v === "string" ? JSON.stringify(v) : `{${v}}`}`);

export function mapTree(root: FigmaNode, components: Component[] = COMPONENTS): MapResult {
  const findings: Finding[] = [];
  let mapped = 0;
  let total = 0;

  const walk = (n: FigmaNode, depth: number): string => {
    const pad = "  ".repeat(depth);
    total++;
    const kids = (n.children ?? []).map((c) => walk(c, depth + 1)).filter(Boolean);
    if (n.type === "TEXT") return `${pad}${n.characters ?? ""}`;
    if (n.fill && n.type !== "INSTANCE") {
      const lit = n.fill.toLowerCase();
      if (!Object.values(TOKENS).includes(lit)) {
        const { token, distance } = nearestToken(lit);
        findings.push({ node: n.name, kind: "token-drift", message: `${n.fill} is not a token (nearest ${token}, distance ${distance})`, fix: token });
      }
    }
    if (n.type === "INSTANCE") {
      const c = findComponent(n.componentName ?? n.name, components);
      if (!c) {
        findings.push({ node: n.name, kind: "unmapped", message: `no component named "${n.componentName ?? n.name}" in the registry; build it or pick one` });
        return `${pad}{/* unmapped: ${n.name} */}`;
      }
      let name = c.name;
      let props = { ...(n.properties ?? {}) };
      if (c.status === "deprecated" && c.replacedBy) {
        findings.push({ node: n.name, kind: "deprecated", message: `${c.name} is deprecated`, fix: c.replacedBy });
        const real = components.find((x) => x.name === c.replacedBy)!;
        name = real.name;
        const next: Record<string, string | boolean> = { theme: "primary" };
        if (props.big === true) next.size = "large";
        props = next;
      }
      const target = components.find((x) => x.name === name)!;
      const out: string[] = [];
      for (const [k, v] of Object.entries(props)) {
        const p = target.props.find((x) => x.name === k);
        if (!p) {
          findings.push({ node: n.name, kind: "bad-prop", message: `${name} has no prop "${k}"` });
          continue;
        }
        if (p.type === "enum" && !p.values?.includes(String(v))) {
          const fix = p.values?.find((x) => x === String(v).toLowerCase()) ?? p.default;
          findings.push({ node: n.name, kind: "bad-prop", message: `${name}.${k}="${v}" is not one of ${p.values?.join(", ")}`, fix: fix === undefined ? undefined : String(fix) });
          continue;
        }
        out.push(attr(k, v));
      }
      mapped++;
      const open = `${name}${out.length ? " " + out.join(" ") : ""}`;
      return kids.length ? `${pad}<${open}>\n${kids.join("\n")}\n${pad}</${name}>` : `${pad}<${open} />`;
    }
    if (!kids.length) return "";
    return `${pad}<div>\n${kids.join("\n")}\n${pad}</div>`;
  };

  return { jsx: walk(root, 0), findings, mapped, total };
}
