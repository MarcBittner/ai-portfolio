import { LEGACY_TONES, TONES, TOKEN_SET, type Tone, type UiNode } from "./schema";
import type { Op } from "./ops";
import { walk } from "./tree";

export type Rule =
  | "button-name"
  | "field-label"
  | "heading-order"
  | "table-caption"
  | "contrast"
  | "token-drift"
  | "long-list"
  | "js-budget"
  | "first-render";

export type Group = "Accessibility" | "Performance" | "Design tokens";

export interface Finding {
  rule: Rule;
  group: Group;
  nodeId: string;
  message: string;
  fix?: Op;
}

export interface Metrics {
  jsGzipBytes: number | null;
  ttfrMs: number | null;
  domRows: number | null;
}

export const BUDGET = { jsGzipBytes: 200 * 1024, ttfrMs: 3000, domRows: 200 };
export const NO_METRICS: Metrics = { jsGzipBytes: null, ttfrMs: null, domRows: null };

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

export function audit(page: UiNode, metrics: Metrics = NO_METRICS): Finding[] {
  const out: Finding[] = [];
  let lastLevel = 0;
  walk(page, (n) => {
    const p = n.props;
    if (n.type === "Button" && !p.label && !p.ariaLabel) {
      out.push({
        rule: "button-name",
        group: "Accessibility",
        nodeId: n.id,
        message: "Button has no visible label or aria-label, so a screen reader announces just \"button\"",
        fix: { kind: "set", id: n.id, prop: "ariaLabel", value: p.icon === "trash" ? "Delete" : "Action" },
      });
    }
    if (n.type === "TextField" && !p.label) {
      out.push({ rule: "field-label", group: "Accessibility", nodeId: n.id, message: "Input has no label", fix: { kind: "set", id: n.id, prop: "label", value: "Field" } });
    }
    if (n.type === "Heading") {
      const level = Number(p.level ?? 2);
      if (lastLevel && level > lastLevel + 1) {
        out.push({
          rule: "heading-order",
          group: "Accessibility",
          nodeId: n.id,
          message: `Heading jumps from h${lastLevel} to h${level}`,
          fix: { kind: "set", id: n.id, prop: "level", value: lastLevel + 1 },
        });
      }
      lastLevel = level;
    }
    if (n.type === "DataTable") {
      if (!p.caption) {
        out.push({ rule: "table-caption", group: "Accessibility", nodeId: n.id, message: "Table has no caption", fix: { kind: "set", id: n.id, prop: "caption", value: "Data" } });
      }
      const rows = Number(p.rows ?? 8);
      if (rows > BUDGET.domRows && p.virtualize !== "on") {
        out.push({
          rule: "long-list",
          group: "Performance",
          nodeId: n.id,
          message: `Table renders ${rows.toLocaleString()} rows into the DOM; the budget is ${BUDGET.domRows}`,
          fix: { kind: "set", id: n.id, prop: "virtualize", value: "on" },
        });
      }
    }
    const tone = p.tone as string | undefined;
    if ((n.type === "Button" || n.type === "Badge") && tone) {
      if (tone in LEGACY_TONES && !(tone in TONES)) {
        out.push({
          rule: "token-drift",
          group: "Design tokens",
          nodeId: n.id,
          message: `tone "${tone}" was retired in ${TOKEN_SET}; it maps to "${LEGACY_TONES[tone]}"`,
          fix: { kind: "set", id: n.id, prop: "tone", value: LEGACY_TONES[tone]! },
        });
      } else if (TONES[tone as Tone]) {
        const t = TONES[tone as Tone];
        const ratio = contrastRatio(t.bg, t.fg);
        if (ratio < 4.5) {
          out.push({
            rule: "contrast",
            group: "Accessibility",
            nodeId: n.id,
            message: `${tone} text on ${tone} background is ${ratio.toFixed(2)}:1; WCAG AA needs 4.5:1`,
            fix: { kind: "set", id: n.id, prop: "tone", value: "caution" },
          });
        }
      }
    }
  });
  if (metrics.jsGzipBytes !== null && metrics.jsGzipBytes > BUDGET.jsGzipBytes) {
    out.push({ rule: "js-budget", group: "Performance", nodeId: "app", message: `Initial JS is ${(metrics.jsGzipBytes / 1024).toFixed(0)} KB gzip; the budget is ${BUDGET.jsGzipBytes / 1024} KB` });
  }
  if (metrics.ttfrMs !== null && metrics.ttfrMs > BUDGET.ttfrMs) {
    out.push({ rule: "first-render", group: "Performance", nodeId: "app", message: `First render took ${Math.round(metrics.ttfrMs)} ms; the budget is ${BUDGET.ttfrMs} ms` });
  }
  return out;
}

export interface BudgetRow {
  id: string;
  label: string;
  value: string;
  limit: string;
  pass: boolean | null;
}

export function budgetRows(page: UiNode, metrics: Metrics): BudgetRow[] {
  let widest = 0;
  walk(page, (n) => {
    if (n.type === "DataTable") widest = Math.max(widest, n.props.virtualize === "on" ? Math.min(Number(n.props.rows ?? 8), 20) : Number(n.props.rows ?? 8));
  });
  const kb = (b: number) => `${(b / 1024).toFixed(1)} KB`;
  return [
    {
      id: "js",
      label: "Initial JavaScript (gzip, measured on the server build)",
      value: metrics.jsGzipBytes === null ? "not measured" : kb(metrics.jsGzipBytes),
      limit: kb(BUDGET.jsGzipBytes),
      pass: metrics.jsGzipBytes === null ? null : metrics.jsGzipBytes <= BUDGET.jsGzipBytes,
    },
    {
      id: "ttfr",
      label: "Time to first render of this page in the sandboxed preview",
      value: metrics.ttfrMs === null ? "not measured" : `${Math.round(metrics.ttfrMs)} ms`,
      limit: `${BUDGET.ttfrMs} ms`,
      pass: metrics.ttfrMs === null ? null : metrics.ttfrMs <= BUDGET.ttfrMs,
    },
    {
      id: "list",
      label: "Widest list on the page (rows in the DOM)",
      value: `${widest.toLocaleString()} rows`,
      limit: `${BUDGET.domRows} rows`,
      pass: widest <= BUDGET.domRows,
    },
  ];
}
