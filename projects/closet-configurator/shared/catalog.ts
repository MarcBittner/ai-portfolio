export type SectionKind = "double-hang" | "long-hang" | "shelves" | "drawers" | "shoes";

export interface Section { kind: SectionKind; width: number }
export interface Design { wallWidth: number; height: number; depth: number; sections: Section[] }

export interface Catalog {
  version: string;
  label: string;
  maxShelfSpan: number;
  maxDrawerWidth: number;
  minDrawerDepth: number;
  minHangDepth: number;
  prices: { panel: number; shelf: number; rod: number; drawer: number; shoeShelf: number };
}

export const PANEL = 0.75;

export const KINDS: Record<SectionKind, string> = {
  "double-hang": "Double hang",
  "long-hang": "Long hang",
  shelves: "Shelves",
  drawers: "Drawers",
  shoes: "Shoe shelves",
};

export const CATALOGS: Record<string, Catalog> = {
  "2026.1": {
    version: "2026.1", label: "2026.1", maxShelfSpan: 36, maxDrawerWidth: 30, minDrawerDepth: 14, minHangDepth: 22,
    prices: { panel: 68, shelf: 24, rod: 19, drawer: 96, shoeShelf: 21 },
  },
  "2026.2": {
    version: "2026.2", label: "2026.2 (new board and drawer hardware)", maxShelfSpan: 30, maxDrawerWidth: 24, minDrawerDepth: 16, minHangDepth: 22,
    prices: { panel: 71, shelf: 26, rod: 19, drawer: 112, shoeShelf: 22 },
  },
};
