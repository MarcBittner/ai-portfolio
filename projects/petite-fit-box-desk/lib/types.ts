export const AREAS = ["inseam", "sleeve", "length", "waist", "shoulder"] as const;
export type Area = (typeof AREAS)[number];

export const DIRECTIONS = ["too_long", "too_short", "too_tight", "too_loose", "good"] as const;
export type Direction = (typeof DIRECTIONS)[number];

export type Category = "jeans" | "trousers" | "top" | "dress" | "jacket";

export type Garment = {
  id: string;
  name: string;
  category: Category;
  /** Inches. Width areas (waist, shoulder) are ease relative to her body: 0 is true to size. */
  fit: Partial<Record<Area, number>>;
  styles: string[];
};

export type Customer = {
  id: string;
  name: string;
  height: string;
  summary: string;
  target: Record<Area, number>;
  likes: string[];
  lastBox: string[];
  samples: { label: string; itemId: string; text: string }[];
};

export type Signal = { itemId: string; area: Area; direction: Direction; strong: boolean; evidence: string };

export type Note = { itemId: string; text: string };

export type Pick = {
  garment: Garment;
  score: number;
  reasons: string[];
  problems: string[];
};

export type Change = { category: Category; from: string; to: string; why: string };
