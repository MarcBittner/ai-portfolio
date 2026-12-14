import { node, type NodeType, type UiNode } from "./schema";
import type { Op } from "./ops";
import { findFirst, nextId } from "./tree";

export interface Planned {
  op?: Op;
  note: string;
  ask: string;
}

const COLOURS: Record<string, string> = {
  red: "red",
  green: "green",
  blue: "primary",
  primary: "primary",
  danger: "danger",
  destructive: "danger",
  grey: "neutral",
  gray: "neutral",
  neutral: "neutral",
  yellow: "warning",
  orange: "warning",
  amber: "warning",
  warning: "warning",
};

function quoted(s: string): string | undefined {
  return /["“']([^"”']{1,60})["”']/.exec(s)?.[1];
}

export function plan(prompt: string, page: UiNode): Planned[] {
  const id = nextId(page);
  const out: Planned[] = [];
  for (const ask of prompt.split(/[.;]|\band then\b/i).map((c) => c.trim()).filter(Boolean)) {
    const c = ask.toLowerCase();
    const label = quoted(ask);

    const paint = /\b(make|turn|set|change|paint)\b.*\b(button|badge)\b/.exec(c);
    const colour = Object.keys(COLOURS).find((k) => new RegExp(`\\b${k}\\b`).test(c));
    if (paint && colour) {
      const type = (paint[2] === "badge" ? "Badge" : "Button") as NodeType;
      const target = findFirst(page, type);
      out.push(
        target
          ? { ask, note: `set ${type} ${target.id} tone to ${COLOURS[colour]}`, op: { kind: "set", id: target.id, prop: "tone", value: COLOURS[colour]! } }
          : { ask, note: `no ${type} on the page to change` },
      );
      continue;
    }

    if (/\b(delete|trash)\b.*\bbutton\b|\bicon button\b/.test(c)) {
      out.push({
        ask,
        note: "insert an icon-only delete button",
        op: { kind: "insert", parentId: "root", node: node(id(), "Button", { icon: "trash", tone: "danger" }) },
      });
      continue;
    }

    if (/\bform\b|sign[ -]?up|log[ -]?in/.test(c)) {
      const fields: UiNode[] = [];
      if (/\bname\b/.test(c)) fields.push(node(id(), "TextField", { label: "Full name", type: "text" }));
      if (/e-?mail|sign[ -]?up|log[ -]?in/.test(c)) fields.push(node(id(), "TextField", { label: "Email", type: "email" }));
      if (/password|sign[ -]?up|log[ -]?in/.test(c)) fields.push(node(id(), "TextField", { label: "Password", type: "password" }));
      const title = /log[ -]?in/.test(c) ? "Log in" : /sign[ -]?up/.test(c) ? "Create your account" : "Contact us";
      const button = label ?? (/log[ -]?in/.test(c) ? "Log in" : /sign[ -]?up/.test(c) ? "Create account" : "Send");
      const card = node(id(), "Card", {}, [
        node(id(), "Heading", { text: title, level: 2 }),
        node(id(), "Stack", { gap: "md" }, [...fields, node(id(), "Button", { label: button, tone: "primary" })]),
      ]);
      out.push({ ask, note: `insert a ${title.toLowerCase()} form with ${fields.length} fields`, op: { kind: "insert", parentId: "root", node: card } });
      continue;
    }

    if (/\btable\b|\bproducts?\b|\binventory\b/.test(c)) {
      out.push({
        ask,
        note: "insert a products table bound to the products source",
        op: { kind: "insert", parentId: "root", node: node(id(), "DataTable", { source: "products", caption: "Products" }) },
      });
      continue;
    }

    if (/\b(heading|title|headline)\b/.test(c) && label) {
      out.push({ ask, note: `insert heading "${label}"`, op: { kind: "insert", parentId: "root", node: node(id(), "Heading", { text: label, level: 1 }) } });
      continue;
    }

    if (/\bgrid\b|\bcarousel\b|\bchart\b|\bmodal\b/.test(c)) {
      const type = /\bgrid\b/.test(c) ? "Grid" : /\bchart\b/.test(c) ? "Chart" : /\bmodal\b/.test(c) ? "Modal" : "Carousel";
      out.push({ ask, note: `insert ${type}`, op: { kind: "insert", parentId: "root", node: node(id(), type as NodeType) } });
      continue;
    }

    out.push({ ask, note: "no matching edit in the rules planner" });
  }
  return out;
}
