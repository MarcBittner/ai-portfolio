import { TONES, type Tone, type UiNode } from "./schema";
import type { Op } from "./ops";
import { walk } from "./tree";

export interface Finding {
  rule: "button-name" | "field-label" | "heading-order" | "table-caption" | "contrast";
  nodeId: string;
  message: string;
  fix?: Op;
}

function channel(v: number): number {
  const s = v / 255;
  return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
}

function luminance(hex: string): number {
  const n = parseInt(hex.slice(1), 16);
  return 0.2126 * channel((n >> 16) & 255) + 0.7152 * channel((n >> 8) & 255) + 0.0722 * channel(n & 255);
}

export function contrastRatio(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi! + 0.05) / (lo! + 0.05);
}

export function audit(page: UiNode): Finding[] {
  const out: Finding[] = [];
  let lastLevel = 0;
  walk(page, (n) => {
    const p = n.props;
    if (n.type === "Button") {
      if (!p.label && !p.ariaLabel) {
        out.push({
          rule: "button-name",
          nodeId: n.id,
          message: "Button has no visible label or aria-label, so a screen reader announces just \"button\"",
          fix: { kind: "set", id: n.id, prop: "ariaLabel", value: p.icon === "trash" ? "Delete" : "Action" },
        });
      }
    }
    if (n.type === "TextField" && !p.label) {
      out.push({ rule: "field-label", nodeId: n.id, message: "Input has no label", fix: { kind: "set", id: n.id, prop: "label", value: "Field" } });
    }
    if (n.type === "Heading") {
      const level = Number(p.level ?? 2);
      if (lastLevel && level > lastLevel + 1) {
        out.push({
          rule: "heading-order",
          nodeId: n.id,
          message: `Heading jumps from h${lastLevel} to h${level}`,
          fix: { kind: "set", id: n.id, prop: "level", value: lastLevel + 1 },
        });
      }
      lastLevel = level;
    }
    if (n.type === "DataTable" && !p.caption) {
      out.push({ rule: "table-caption", nodeId: n.id, message: "Table has no caption", fix: { kind: "set", id: n.id, prop: "caption", value: "Products" } });
    }
    const tone = p.tone as Tone | undefined;
    if ((n.type === "Button" || n.type === "Badge") && tone && TONES[tone]) {
      const ratio = contrastRatio(TONES[tone].bg, TONES[tone].fg);
      if (ratio < 4.5) {
        out.push({
          rule: "contrast",
          nodeId: n.id,
          message: `${tone} text on ${tone} background is ${ratio.toFixed(2)}:1; WCAG AA needs 4.5:1`,
          fix: { kind: "set", id: n.id, prop: "tone", value: "primary" },
        });
      }
    }
  });
  return out;
}
