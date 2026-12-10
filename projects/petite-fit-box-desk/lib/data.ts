import type { Customer, Garment } from "./types";

// All people and garments here are invented sample data.
const g = (id: string, name: string, category: Garment["category"], fit: Garment["fit"], styles: string[]): Garment => ({
  id, name, category, fit, styles,
});

export const CATALOG: Garment[] = [
  g("jn-01", "Straight Leg Jean, 28 in", "jeans", { inseam: 28, waist: 0 }, ["classic", "denim"]),
  g("jn-02", "Ankle Slim Jean, 26 in", "jeans", { inseam: 26, waist: -0.5 }, ["classic", "denim"]),
  g("jn-03", "Cropped Straight Jean, 25 in", "jeans", { inseam: 25, waist: 0 }, ["relaxed", "denim"]),
  g("jn-04", "High Rise Flare, 29 in", "jeans", { inseam: 29, waist: 0 }, ["trend", "denim"]),
  g("jn-05", "Easy Taper Jean, 24.5 in", "jeans", { inseam: 24.5, waist: 1 }, ["relaxed", "denim"]),
  g("tr-01", "Pleated Work Trouser, 27.5 in", "trousers", { inseam: 27.5, waist: 0 }, ["classic", "work"]),
  g("tr-02", "Cigarette Pant, 25.5 in", "trousers", { inseam: 25.5, waist: -0.5 }, ["classic", "work"]),
  g("tr-03", "Pull-On Ankle Pant, 25 in", "trousers", { inseam: 25, waist: 0.5 }, ["relaxed", "work"]),
  g("tr-04", "Wide Leg Crop, 23.5 in", "trousers", { inseam: 23.5, waist: 0 }, ["trend"]),
  g("tp-01", "Silk Blend Blouse", "top", { sleeve: 22.5, shoulder: 0.5, waist: 0.5 }, ["classic", "work"]),
  g("tp-02", "Fitted Rib Knit", "top", { sleeve: 21.25, shoulder: -0.25, waist: -0.5 }, ["classic"]),
  g("tp-03", "Three-Quarter Sleeve Tee", "top", { sleeve: 16, shoulder: 0, waist: 0 }, ["relaxed"]),
  g("tp-04", "Short Boxy Sweater", "top", { sleeve: 20.5, shoulder: 0.5, waist: 1 }, ["relaxed", "trend"]),
  g("dr-01", "Wrap Dress, 39 in", "dress", { length: 39, waist: 0, sleeve: 21.5 }, ["classic", "work"]),
  g("dr-02", "Knee Shift Dress, 35.5 in", "dress", { length: 35.5, waist: 0.5 }, ["classic"]),
  g("dr-03", "Mini Sweater Dress, 32 in", "dress", { length: 32, waist: -0.5, sleeve: 21 }, ["trend"]),
  g("dr-04", "Tiered Midi, 42 in", "dress", { length: 42, waist: 1 }, ["relaxed", "trend"]),
  g("dr-05", "Petite Midi Dress, 37.5 in", "dress", { length: 37.5, waist: 0, sleeve: 21.5 }, ["classic", "work"]),
  g("jk-01", "Tailored Blazer", "jacket", { sleeve: 23, shoulder: 0.5, waist: 0.5 }, ["classic", "work"]),
  g("jk-02", "Petite Cut Blazer", "jacket", { sleeve: 21.5, shoulder: 0, waist: 0 }, ["classic", "work"]),
  g("jk-03", "Cropped Denim Jacket", "jacket", { sleeve: 21, shoulder: 0.25, waist: 0.5 }, ["relaxed", "denim"]),
  g("jk-04", "Collarless Knit Jacket", "jacket", { sleeve: 20.5, shoulder: -0.25, waist: 0 }, ["classic"]),
];

export const CUSTOMERS: Customer[] = [
  {
    id: "maya",
    name: "Maya R.",
    height: "5 ft 1 in",
    summary: "Works in an office three days a week. Likes classic pieces.",
    target: { inseam: 28, sleeve: 23, length: 39, waist: 0, shoulder: 0.5 },
    likes: ["classic", "work"],
    lastBox: ["jn-01", "jk-01", "dr-01"],
    samples: [
      { label: "Jeans bunched", itemId: "jn-01", text: "The jeans bunched up at my ankles, way too long. Waist was perfect." },
      { label: "Sleeves swallowed her hands", itemId: "jk-01", text: "Love the color but the sleeves swallowed my hands and the shoulders were a bit big." },
      { label: "Dress hit mid-shin", itemId: "dr-01", text: "The dress was a little long on me, it hit mid-shin." },
    ],
  },
  {
    id: "dana",
    name: "Dana K.",
    height: "4 ft 11 in",
    summary: "Weekend and school-run wardrobe. Likes relaxed shapes.",
    target: { inseam: 25, sleeve: 21, length: 35.5, waist: 0, shoulder: 0 },
    likes: ["relaxed", "denim"],
    lastBox: ["jn-05", "tp-04", "dr-02"],
    samples: [
      { label: "Waist gaped", itemId: "jn-05", text: "Super comfy but the waist gaped at the back, too loose." },
      { label: "Sweater too boxy", itemId: "tp-04", text: "Sweater felt really baggy around the middle." },
    ],
  },
  {
    id: "priya",
    name: "Priya S.",
    height: "5 ft 3 in",
    summary: "Client-facing job. Wants a sharper look.",
    target: { inseam: 26, sleeve: 21.5, length: 36, waist: 0, shoulder: 0 },
    likes: ["classic", "work", "trend"],
    lastBox: ["tr-02", "tp-02", "dr-03"],
    samples: [
      { label: "Pants snug", itemId: "tr-02", text: "Trousers were too tight in the waist, couldn't sit comfortably." },
      { label: "Dress too short", itemId: "dr-03", text: "That dress was way too short for work." },
    ],
  },
];

export const garment = (id: string) => CATALOG.find((x) => x.id === id);
export const customer = (id: string) => CUSTOMERS.find((x) => x.id === id);
