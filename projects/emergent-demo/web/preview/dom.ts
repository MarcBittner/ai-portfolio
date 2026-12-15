import { LEGACY_TONES, TONES, type Tone, type UiNode } from "../core/schema";
import { validateTree } from "../core/validate";
import { tableData } from "../core/rows";
import { visibleRange } from "../core/window";

export const ROW_H = 28;
export const VIEW_H = 224;

function el<K extends keyof HTMLElementTagNameMap>(tag: K, cls?: string, text?: string): HTMLElementTagNameMap[K] {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return e;
}

function toneStyle(e: HTMLElement, tone: unknown) {
  const key = String(tone ?? "neutral");
  const t = TONES[key as Tone] ?? TONES.neutral;
  e.style.background = t.bg;
  e.style.color = t.fg;
  if (!(key in TONES) && key in LEGACY_TONES) e.dataset.drift = key;
}

function table(n: UiNode): HTMLElement {
  const data = tableData(String(n.props.source ?? "products"));
  const total = Number(n.props.rows ?? 8);
  const virtual = n.props.virtualize === "on";
  const scroller = el("div", "ui-scroll");
  scroller.tabIndex = 0;
  scroller.setAttribute("role", "region");
  scroller.setAttribute("aria-label", `${n.props.caption ?? "Data"} rows`);
  scroller.style.maxHeight = `${VIEW_H}px`;
  const t = el("table", "ui-table");
  if (n.props.caption) t.append(el("caption", undefined, String(n.props.caption)));
  const head = el("tr");
  for (const c of data.columns) {
    const th = el("th", undefined, c);
    th.scope = "col";
    head.append(th);
  }
  const thead = el("thead");
  thead.append(head);
  t.append(thead);
  const body = el("tbody");
  t.append(body);
  scroller.append(t);

  const paint = (scrollTop: number) => {
    body.replaceChildren();
    const { first, last } = virtual ? visibleRange(scrollTop, ROW_H, VIEW_H, total) : { first: 0, last: total };
    const spacer = (px: number) => {
      const tr = el("tr");
      const td = el("td");
      td.colSpan = data.columns.length;
      td.style.height = `${px}px`;
      td.style.padding = "0";
      td.style.border = "0";
      tr.append(td);
      tr.setAttribute("aria-hidden", "true");
      return tr;
    };
    if (virtual && first > 0) body.append(spacer(first * ROW_H));
    for (let i = first; i < last; i++) {
      const tr = el("tr");
      tr.dataset.row = String(i);
      tr.style.height = `${ROW_H}px`;
      for (const v of data.row(i)) tr.append(el("td", undefined, v));
      body.append(tr);
    }
    if (virtual && last < total) body.append(spacer((total - last) * ROW_H));
  };
  paint(0);
  if (virtual) scroller.addEventListener("scroll", () => paint(scroller.scrollTop), { passive: true });
  return scroller;
}

function build(n: UiNode, children: HTMLElement[], fresh: Set<string>): HTMLElement {
  const p = n.props;
  let e: HTMLElement;
  switch (n.type) {
    case "Card":
      e = el("section", "ui-card");
      break;
    case "Stack":
      e = el("div", `ui-stack gap-${p.gap ?? "md"}`);
      break;
    case "Heading":
      e = el(`h${Math.min(Math.max(Number(p.level ?? 2), 1), 4)}` as "h1", "ui-heading", String(p.text ?? ""));
      break;
    case "Text":
      e = el("p", "ui-text", String(p.text ?? ""));
      break;
    case "TextField": {
      const input = el("input", "ui-input");
      input.type = String(p.type ?? "text");
      if (p.placeholder) input.placeholder = String(p.placeholder);
      if (p.label) {
        e = el("label", "ui-field");
        e.append(el("span", undefined, String(p.label)), input);
      } else {
        e = input;
      }
      break;
    }
    case "Button": {
      const b = el("button", "ui-button");
      b.type = "button";
      const glyph = p.icon === "trash" ? "\u{1F5D1}" : p.icon === "plus" ? "+" : "";
      if (glyph) {
        const g = el("span", undefined, glyph);
        g.setAttribute("aria-hidden", "true");
        b.append(g);
      }
      if (p.label) b.append(document.createTextNode(` ${p.label}`));
      else if (p.ariaLabel) b.setAttribute("aria-label", String(p.ariaLabel));
      toneStyle(b, p.tone ?? "primary");
      e = b;
      break;
    }
    case "Badge":
      e = el("span", "ui-badge", String(p.text ?? ""));
      toneStyle(e, p.tone);
      break;
    case "DataTable":
      e = table(n);
      break;
    default:
      e = el("div", "ui-unknown", "blocked component");
  }
  e.dataset.nodeId = n.id;
  if (fresh.has(n.id)) e.classList.add("fresh");
  for (const c of children) e.append(c);
  return e;
}

function toDom(n: UiNode, fresh: Set<string>): HTMLElement {
  return build(n, n.children.map((c) => toDom(c, fresh)), fresh);
}

export interface RenderResult {
  nodes: number;
  domRows: number;
  ms: number;
  refused?: string;
}

export function renderInto(host: HTMLElement, tree: UiNode, fresh: string[]): RenderResult {
  const t0 = performance.now();
  const bad = validateTree(tree);
  if (bad) {
    const alert = el("p", "ui-refused", `Preview refused this tree: ${bad.message}`);
    alert.setAttribute("role", "alert");
    host.replaceChildren(alert);
    return { nodes: 0, domRows: 0, ms: performance.now() - t0, refused: bad.message };
  }
  const root = toDom(tree, new Set(fresh));
  host.replaceChildren(root);
  return {
    nodes: host.querySelectorAll("[data-node-id]").length,
    domRows: host.querySelectorAll("tbody tr[data-row]").length,
    ms: Math.round((performance.now() - t0) * 10) / 10,
  };
}
