export type Kind = "sofa" | "armchair" | "coffee" | "tv" | "bookcase" | "bed" | "nightstand" | "dresser" | "desk" | "chair" | "lamp" | "side";
export type Item = { sku: string; name: string; kind: Kind; w: number; d: number; h: number; price: number; colour: string };
export type Wall = "back" | "front" | "left" | "right";
export type Room = {
  id: string; name: string; w: number; d: number; budget: number; wish: string; needs: Kind[];
  door: { wall: Wall; at: number; width: number; hinge: "low" | "high" };
  window: { wall: Wall; at: number; width: number; sill: number };
};

const item = (sku: string, name: string, kind: Kind, w: number, d: number, h: number, price: number, colour: string): Item =>
  ({ sku, name, kind, w, d, h, price, colour });

// Inches and US dollars, all made up.
export const CATALOGUE: Item[] = [
  item("sofa-3-grey", "Three-seat sofa, grey", "sofa", 84, 36, 32, 899, "#8a8f98"),
  item("sofa-3-rust", "Three-seat sofa, rust", "sofa", 90, 38, 33, 1199, "#b5562f"),
  item("sofa-2-green", "Two-seat sofa, green", "sofa", 64, 34, 31, 649, "#4f7a5a"),
  item("arm-blue", "Armchair, blue", "armchair", 32, 33, 34, 379, "#3f6391"),
  item("arm-oat", "Slim armchair, oat", "armchair", 28, 30, 32, 289, "#cbb894"),
  item("coffee-oak", "Coffee table, oak", "coffee", 44, 22, 17, 219, "#b88a55"),
  item("coffee-round", "Small coffee table, black", "coffee", 30, 30, 16, 149, "#33363b"),
  item("tv-wide", "Television stand, wide", "tv", 70, 17, 22, 329, "#5d4a3a"),
  item("tv-small", "Television stand, small", "tv", 48, 16, 20, 199, "#e3ded3"),
  item("case-tall", "Tall bookcase", "bookcase", 32, 13, 72, 189, "#8b6a48"),
  item("case-low", "Low bookcase", "bookcase", 48, 13, 30, 159, "#d9c6a3"),
  item("bed-queen", "Queen bed", "bed", 63, 84, 24, 949, "#7d8fb3"),
  item("bed-full", "Full bed", "bed", 57, 79, 23, 749, "#a3b59a"),
  item("night-oak", "Nightstand, oak", "nightstand", 20, 16, 24, 119, "#b88a55"),
  item("night-white", "Narrow nightstand, white", "nightstand", 16, 15, 23, 89, "#ebe8e1"),
  item("dresser-6", "Six-drawer dresser", "dresser", 60, 19, 34, 529, "#6f5644"),
  item("dresser-tall", "Tall five-drawer chest", "dresser", 32, 18, 50, 399, "#e3ded3"),
  item("desk-wide", "Desk, 55 inches", "desk", 55, 26, 30, 329, "#b88a55"),
  item("desk-small", "Desk, 42 inches", "desk", 42, 22, 30, 199, "#ebe8e1"),
  item("chair-task", "Desk chair", "chair", 25, 25, 36, 179, "#33363b"),
  item("chair-wood", "Wooden chair", "chair", 18, 20, 33, 79, "#8b6a48"),
  item("lamp-floor", "Floor lamp", "lamp", 14, 14, 62, 79, "#e2b54a"),
  item("side-table", "Side table", "side", 18, 18, 22, 69, "#9c7a55"),
];
export const bySku = new Map(CATALOGUE.map((i) => [i.sku, i]));

export const KIND_WORD: Record<Kind, string> = {
  sofa: "sofa", armchair: "armchair", coffee: "coffee table", tv: "television stand", bookcase: "bookcase", bed: "bed",
  nightstand: "nightstand", dresser: "chest of drawers", desk: "desk", chair: "chair", lamp: "lamp", side: "side table",
};

export const ROOMS: Room[] = [
  {
    id: "living", name: "Living room", w: 168, d: 156, budget: 2400, needs: ["sofa"],
    wish: "A place for four people to watch films, and somewhere to keep books.",
    door: { wall: "front", at: 8, width: 34, hinge: "low" }, window: { wall: "back", at: 54, width: 60, sill: 32 },
  },
  {
    id: "bedroom", name: "Bedroom", w: 138, d: 144, budget: 2000, needs: ["bed"],
    wish: "A calm bedroom for two people, with room for their clothes.",
    door: { wall: "left", at: 102, width: 32, hinge: "high" }, window: { wall: "right", at: 44, width: 48, sill: 36 },
  },
  {
    id: "study", name: "Small study", w: 120, d: 114, budget: 1300, needs: ["desk", "chair"],
    wish: "Work at a desk in daylight, and a soft seat to read in.",
    door: { wall: "right", at: 72, width: 32, hinge: "high" }, window: { wall: "back", at: 30, width: 54, sill: 32 },
  },
];
