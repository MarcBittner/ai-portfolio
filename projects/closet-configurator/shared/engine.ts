import { Catalog, Design, KINDS, PANEL, Section, SectionKind } from "./catalog.js";

export interface Problem { section: number | null; message: string }
export interface Part {
  material: "panel" | "shelf" | "rod" | "drawer" | "knob";
  x: number; y: number; z: number;
  w: number; h: number; d: number;
}
export interface Quote { problems: Problem[]; price: number; usedWidth: number; parts: number }

const SHELVES: Record<SectionKind, number> = { "double-hang": 1, "long-hang": 1, shelves: 6, drawers: 3, shoes: 7 };
const RODS: Record<SectionKind, number> = { "double-hang": 2, "long-hang": 1, shelves: 0, drawers: 0, shoes: 0 };
const DRAWERS = 4;

export function usedWidth(design: Design): number {
  return design.sections.reduce((sum, s) => sum + s.width, 0) + PANEL * (design.sections.length + 1);
}

export function problems(design: Design, catalog: Catalog): Problem[] {
  const out: Problem[] = [];
  if (design.sections.length === 0) out.push({ section: null, message: "Add at least one section." });
  const used = usedWidth(design);
  if (used > design.wallWidth) {
    out.push({ section: null, message: `Sections need ${used}" but the wall is ${design.wallWidth}".` });
  }
  design.sections.forEach((s: Section, i) => {
    const name = `Section ${i + 1} (${KINDS[s.kind]})`;
    if ((s.kind === "shelves" || s.kind === "shoes") && s.width > catalog.maxShelfSpan) {
      out.push({ section: i, message: `${name}: a ${s.width}" shelf will sag. Limit is ${catalog.maxShelfSpan}".` });
    }
    if (s.kind === "drawers") {
      if (s.width > catalog.maxDrawerWidth) {
        out.push({ section: i, message: `${name}: drawer fronts go up to ${catalog.maxDrawerWidth}" wide.` });
      }
      if (design.depth < catalog.minDrawerDepth) {
        out.push({ section: i, message: `${name}: drawer slides need ${catalog.minDrawerDepth}" of depth.` });
      }
    }
    if ((s.kind === "double-hang" || s.kind === "long-hang") && design.depth < catalog.minHangDepth) {
      out.push({ section: i, message: `${name}: hangers need ${catalog.minHangDepth}" of depth.` });
    }
  });
  return out;
}

/** Boxes in inches, origin at the floor centre of the back wall. Price and 3D view both read this list. */
export function parts(design: Design): Part[] {
  const out: Part[] = [];
  const { height: H, depth: D } = design;
  const left = -usedWidth(design) / 2;
  const panel = (x: number) => out.push({ material: "panel", x: x + PANEL / 2, y: H / 2, z: D / 2, w: PANEL, h: H, d: D });
  let x = left;
  panel(x);
  x += PANEL;
  for (const s of design.sections) {
    const cx = x + s.width / 2;
    const shelf = (y: number) => out.push({ material: "shelf", x: cx, y, z: D / 2, w: s.width, h: PANEL, d: D });
    const rod = (y: number) => out.push({ material: "rod", x: cx, y, z: D / 2, w: s.width, h: 1.2, d: 1.2 });
    const n = SHELVES[s.kind];
    if (s.kind === "double-hang") { shelf(H - 10); rod(H - 13); rod(H / 2 - 6); }
    else if (s.kind === "long-hang") { shelf(H - 10); rod(H - 13); }
    else if (s.kind === "drawers") {
      for (let i = 0; i < DRAWERS; i++) {
        const y = 4 + i * 10 + 4.75;
        out.push({ material: "drawer", x: cx, y, z: D - 0.4, w: s.width - 0.5, h: 9.5, d: 0.8 });
        out.push({ material: "knob", x: cx, y: y + 2, z: D + 0.5, w: 4, h: 0.8, d: 1 });
      }
      for (let i = 0; i < n; i++) shelf(46 + i * ((H - 50) / n));
    } else for (let i = 0; i < n; i++) shelf(4 + i * ((H - 14) / (n - 1)));
    x += s.width;
    panel(x);
    x += PANEL;
  }
  return out;
}

export function price(design: Design, catalog: Catalog, markup: number): number {
  const p = catalog.prices;
  let total = p.panel * (design.sections.length + 1) * (design.height / 96) * (design.depth / 16);
  for (const s of design.sections) {
    const wide = s.width / 24;
    total += (s.kind === "shoes" ? p.shoeShelf : p.shelf) * SHELVES[s.kind] * wide * (design.depth / 16);
    total += p.rod * RODS[s.kind] * wide;
    if (s.kind === "drawers") total += p.drawer * DRAWERS * wide;
  }
  return Math.round(total * (1 + markup));
}

export function quote(design: Design, catalog: Catalog, markup: number): Quote {
  return {
    problems: problems(design, catalog),
    price: price(design, catalog, markup),
    usedWidth: usedWidth(design),
    parts: parts(design).length,
  };
}

export function parseDesign(input: unknown): Design {
  const d = input as Partial<Design> | null;
  const num = (v: unknown, min: number, max: number, name: string) => {
    if (typeof v !== "number" || !Number.isFinite(v) || v < min || v > max) throw new Error(`${name} must be ${min} to ${max}`);
    return v;
  };
  if (!d || !Array.isArray(d.sections) || d.sections.length > 10) throw new Error("sections must be a list of at most 10");
  return {
    wallWidth: num(d.wallWidth, 36, 240, "wallWidth"),
    height: num(d.height, 72, 120, "height"),
    depth: num(d.depth, 12, 30, "depth"),
    sections: d.sections.map((s: Section) => {
      if (!s || !(s.kind in KINDS)) throw new Error("unknown section kind");
      return { kind: s.kind, width: num(s.width, 12, 48, "section width") };
    }),
  };
}
