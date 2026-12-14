// All parts, makers, suppliers and numbers are invented.
export type Category = "brake-pad" | "oil-filter" | "battery" | "wiper" | "belt";
export type Lifecycle = "active" | "superseded" | "discontinued";

export interface Part {
  id: string;
  mpn: string;
  maker: string;
  category: Category;
  fit: string;
  value: number | null;
  rating: number | null;
  grade: number | null;
  family: string | null;
  lifecycle: Lifecycle;
  description: string;
}

export interface Offer {
  partId: string;
  supplier: string;
  sku: string;
  stock: number;
  price: number;
  restockDays: number;
}

function part(
  id: string, mpn: string, maker: string, category: Category, fit: string,
  spec: { value?: number; rating?: number; grade?: number; family?: string; lifecycle?: Lifecycle },
  description: string,
): Part {
  return {
    id, mpn, maker, category, fit, description,
    value: spec.value ?? null,
    rating: spec.rating ?? null,
    grade: spec.grade ?? null,
    family: spec.family ?? null,
    lifecycle: spec.lifecycle ?? "active",
  };
}

// fit: TRN = transit-class van, SPR = sprinter-class van, H6/H7 = battery group size, UNI = universal.
// grade: 1 = OEM, 2 = premium aftermarket, 3 = economy. A part may be replaced by the same grade or better.
export const PARTS: Part[] = [
  part("pad-trn-a", "RB-PAD-TRN-F-CER", "Ridgeline Brake", "brake-pad", "TRN", { grade: 2, family: "front-ceramic" }, "Front brake pad set, TRN van, ceramic, premium"),
  part("pad-trn-o", "HB-BP2210-CER", "Harbor Brake", "brake-pad", "TRN", { grade: 1, family: "front-ceramic" }, "Front brake pad set, TRN van, ceramic, OEM"),
  part("pad-trn-e", "HB-BP2210-ECO", "Harbor Brake", "brake-pad", "TRN", { grade: 3, family: "front-ceramic" }, "Front brake pad set, TRN van, ceramic, economy"),
  part("pad-spr", "RB-PAD-SPR-F-CER", "Ridgeline Brake", "brake-pad", "SPR", { grade: 2, family: "front-ceramic" }, "Front brake pad set, SPR van, ceramic, premium"),
  part("oil-trn-a", "HF-OF-TRN-35", "Harbor Filter", "oil-filter", "TRN", { grade: 2, family: "spin-on-m20" }, "Oil filter, TRN van, spin-on M20, premium"),
  part("oil-trn-b", "CF-OIL-TRN-77", "Clearflow", "oil-filter", "TRN", { grade: 2, family: "spin-on-m20" }, "Oil filter, TRN van, spin-on M20, premium"),
  part("oil-spr", "HF-OF-SPR-41", "Harbor Filter", "oil-filter", "SPR", { grade: 2, family: "spin-on-m22" }, "Oil filter, SPR van, spin-on M22, premium"),
  part("bat-a", "VC-BAT-H6-65A", "Voltcore", "battery", "H6", { rating: 650, grade: 2, family: "flooded" }, "Battery group H6, 650 CCA, flooded"),
  part("bat-b", "VC-BAT-H6-65B", "Voltcore", "battery", "H6", { rating: 760, grade: 2, family: "agm" }, "Battery group H6, 760 CCA, AGM"),
  part("bat-c", "MA-BAT-H6-80F", "Metro Auto", "battery", "H6", { rating: 800, grade: 2, family: "flooded" }, "Battery group H6, 800 CCA, flooded"),
  part("bat-d", "MA-BAT-H6-54F", "Metro Auto", "battery", "H6", { rating: 540, grade: 3, family: "flooded" }, "Battery group H6, 540 CCA, flooded, economy"),
  part("bat-e", "VC-BAT-H7-65A", "Voltcore", "battery", "H7", { rating: 650, grade: 2, family: "flooded" }, "Battery group H7, 650 CCA, flooded"),
  part("wip-22", "CV-WB-22", "Clearview", "wiper", "UNI", { value: 22, grade: 2, family: "hook-arm" }, "Wiper blade 22 in, hook arm"),
  part("wip-24", "CV-WB-24", "Clearview", "wiper", "UNI", { value: 24, grade: 2, family: "hook-arm" }, "Wiper blade 24 in, hook arm"),
  part("belt-a", "TB-SERP-TRN-1710", "Torque Belt", "belt", "TRN", { value: 1710, grade: 2, family: "serpentine-6rib", lifecycle: "superseded" }, "Serpentine belt 1710 mm, TRN van, 6 rib"),
  part("belt-b", "TB-SERP-TRN-1710N", "Torque Belt", "belt", "TRN", { value: 1710, grade: 2, family: "serpentine-6rib" }, "Serpentine belt 1710 mm, TRN van, 6 rib, replaces 1710"),
];

const offer = (partId: string, supplier: string, sku: string, stock: number, price: number, restockDays: number): Offer =>
  ({ partId, supplier, sku, stock, price, restockDays });

export const OFFERS: Offer[] = [
  offer("pad-trn-a", "Fleetline Parts", "FL-PAD-TA", 10, 61, 21),
  offer("pad-trn-a", "Metro Auto Supply", "MA-PD-TA", 6, 66, 14),
  offer("pad-trn-o", "Fleetline Parts", "FL-PAD-TO", 400, 78, 7),
  offer("pad-trn-e", "Dockside Distribution", "DD-PAD-TE", 900, 39, 7),
  offer("pad-spr", "Metro Auto Supply", "MA-PD-SP", 150, 72, 10),
  offer("oil-trn-a", "Fleetline Parts", "FL-OIL-TA", 140, 7.2, 7),
  offer("oil-trn-a", "Dockside Distribution", "DD-OIL-TA", 120, 7.6, 7),
  offer("oil-trn-b", "Metro Auto Supply", "MA-OIL-TB", 300, 6.9, 7),
  offer("oil-spr", "Dockside Distribution", "DD-HF41", 90, 9.1, 10),
  offer("bat-a", "Fleetline Parts", "FL-BAT-65A", 18, 148, 30),
  offer("bat-b", "Metro Auto Supply", "MA-BAT-65B", 60, 214, 21),
  offer("bat-c", "Dockside Distribution", "DD-BAT-80F", 75, 162, 14),
  offer("bat-d", "Dockside Distribution", "DD-BAT-54F", 200, 109, 14),
  offer("bat-e", "Fleetline Parts", "FL-BAT-H7", 90, 151, 14),
  offer("wip-22", "Fleetline Parts", "FL-WB-22", 260, 6.4, 7),
  offer("wip-22", "Metro Auto Supply", "MA-WB-22", 140, 6.9, 7),
  offer("wip-24", "Fleetline Parts", "FL-WB-24", 220, 6.8, 7),
  offer("belt-a", "Dockside Distribution", "DD-SERP-1710", 12, 31, 56),
  offer("belt-b", "Fleetline Parts", "FL-SERP-1710N", 130, 33, 10),
];

export const SAMPLE_ORDERS = `repair order, qty per vehicle, part as written
BRK-F, 1, rb pad trn f cer
OIL-T, 1, HF-OF-TRN-35-EA
OIL-S, 1, DD-HF41
BAT, 1, VC-BAT-H6-65A
WIPE, 2, 22 in wiper blade
BELT, 1, TB-SERP-TRN-1710
PADS-X, 1, the pads for the big vans
BAT-X, 1, VC-BAT-H6-65`;
