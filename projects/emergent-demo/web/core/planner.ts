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
  caution: "caution",
};

function quoted(s: string): string | undefined {
  return /["“']([^"”']{1,60})["”']/.exec(s)?.[1];
}

function inserts(parentId: string, n: UiNode, out: Op[] = []): Op[] {
  out.push({ kind: "insert", parentId, node: { ...n, children: [] } });
  for (const c of n.children) inserts(n.id, c, out);
  return out;
}

function build(ask: string, note: string, tree: UiNode): Planned[] {
  return inserts("root", tree).map((op, i) => ({
    ask,
    op,
    note: i === 0 ? note : `insert ${op.kind === "insert" ? op.node.type : ""} ${op.kind === "insert" ? op.node.id : ""}`.trim(),
  }));
}

export function plan(prompt: string, page: UiNode): Planned[] {
  const id = nextId(page);
  const out: Planned[] = [];
  for (const ask of prompt.split(/[.;]|\band then\b/i).map((c) => c.trim()).filter(Boolean)) {
    const c = ask.toLowerCase();
    const label = quoted(ask);

    const hex = /#[0-9a-f]{3,8}\b/i.exec(ask)?.[0];
    const paint = /\b(make|turn|set|change|paint)\b.*\b(button|badge)\b/.exec(c);
    const colour = hex ?? Object.keys(COLOURS).find((k) => new RegExp(`\\b${k}\\b`).test(c));
    if (paint && colour) {
      const type = (paint[2] === "badge" ? "Badge" : "Button") as NodeType;
      const target = findFirst(page, type);
      const value = hex ?? COLOURS[colour]!;
      out.push(
        target
          ? { ask, note: `set ${type} ${target.id} tone to ${value}`, op: { kind: "set", id: target.id, prop: "tone", value } }
          : { ask, note: `no ${type} on the page to change` },
      );
      continue;
    }

    if (/\b(delete|trash)\b.*\bbutton\b|\bicon button\b/.test(c)) {
      out.push(...build(ask, "insert an icon-only delete button", node(id(), "Button", { icon: "trash", tone: "danger" })));
      continue;
    }

    if (/\blanding\b|\bhero\b/.test(c)) {
      const headline = label ?? "Ship your idea this week";
      const card = node(id(), "Card", {}, [
        node(id(), "Heading", { text: headline, level: 1 }),
        node(id(), "Stack", { gap: "md" }, [
          node(id(), "Badge", { text: "New", tone: "neutral" }),
          node(id(), "Text", { text: "Describe the app you want and get a working first version in minutes." }),
          node(id(), "Button", { label: "Get started", tone: "primary" }),
        ]),
      ]);
      out.push(...build(ask, `insert a landing page card with headline "${headline}"`, card));
      continue;
    }

    if (/\bbooking\b|\bappointment\b/.test(c)) {
      const card = node(id(), "Card", {}, [
        node(id(), "Heading", { text: "Book a visit", level: 2 }),
        node(id(), "Stack", { gap: "md" }, [
          node(id(), "TextField", { label: "Full name", type: "text" }),
          node(id(), "TextField", { label: "Email", type: "email" }),
          node(id(), "TextField", { label: "Preferred time", type: "text", placeholder: "Tuesday morning" }),
          node(id(), "Button", { label: label ?? "Request booking", tone: "primary" }),
        ]),
      ]);
      out.push(...build(ask, "insert a booking form with 3 fields", card));
      continue;
    }

    if (/\bdashboard\b/.test(c)) {
      const card = node(id(), "Card", {}, [
        node(id(), "Heading", { text: "Orders dashboard", level: 2 }),
        node(id(), "Stack", { gap: "sm" }, [
          node(id(), "Badge", { text: "12 open", tone: "primary" }),
          node(id(), "Badge", { text: "3 late", tone: "danger" }),
          node(id(), "DataTable", { source: "products", caption: "Recent products", rows: 8, virtualize: "off" }),
        ]),
      ]);
      out.push(...build(ask, "insert a dashboard with two badges and a table", card));
      continue;
    }

    if (/\bform\b|sign[ -]?up|log[ -]?in/.test(c)) {
      const title = /log[ -]?in/.test(c) ? "Log in" : /sign[ -]?up/.test(c) ? "Create your account" : "Contact us";
      if (findHeading(page, title)) {
        out.push({ ask, note: `a "${title}" form is already on the page` });
        continue;
      }
      const fields: UiNode[] = [];
      if (/\bname\b/.test(c)) fields.push(node(id(), "TextField", { label: "Full name", type: "text" }));
      if (/e-?mail|sign[ -]?up|log[ -]?in/.test(c)) fields.push(node(id(), "TextField", { label: "Email", type: "email" }));
      if (/password|sign[ -]?up|log[ -]?in/.test(c)) fields.push(node(id(), "TextField", { label: "Password", type: "password" }));
      const button = label ?? (/log[ -]?in/.test(c) ? "Log in" : /sign[ -]?up/.test(c) ? "Create account" : "Send");
      const card = node(id(), "Card", {}, [
        node(id(), "Heading", { text: title, level: 2 }),
        node(id(), "Stack", { gap: "md" }, [...fields, node(id(), "Button", { label: button, tone: "primary" })]),
      ]);
      out.push(...build(ask, `insert a ${title.toLowerCase()} form with ${fields.length} fields`, card));
      continue;
    }

    if (/\btable\b|\bproducts?\b|\binventory\b|\bcrm\b|\bcontacts?\b/.test(c)) {
      const crm = /\bcrm\b|\bcontacts?\b/.test(c);
      const table = crm
        ? node(id(), "DataTable", { source: "contacts", caption: "Contacts", rows: 12, virtualize: "off" })
        : node(id(), "DataTable", { source: "products", caption: "Products", rows: 2000, virtualize: "off" });
      out.push(...build(ask, `insert a ${crm ? "CRM contacts" : "products"} table of ${table.props.rows} rows`, table));
      continue;
    }

    if (/\b(heading|title|headline)\b/.test(c) && label) {
      out.push(...build(ask, `insert heading "${label}"`, node(id(), "Heading", { text: label, level: 1 })));
      continue;
    }

    if (/\bgrid\b|\bcarousel\b|\bchart\b|\bmodal\b/.test(c)) {
      const type = /\bgrid\b/.test(c) ? "Grid" : /\bchart\b/.test(c) ? "Chart" : /\bmodal\b/.test(c) ? "Modal" : "Carousel";
      out.push({ ask, note: `insert ${type}`, op: { kind: "insert", parentId: "root", node: node(id(), type as NodeType) } });
      continue;
    }

    out.push({ ask, note: "no matching edit in the rules engine" });
  }
  return out;
}

function findHeading(page: UiNode, text: string): boolean {
  if (page.type === "Heading" && page.props.text === text) return true;
  return page.children.some((c) => findHeading(c, text));
}
