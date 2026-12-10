import type { Line, Order } from "./reconcile";

export const JOB = "Cedar Row townhomes, building B (sample job)";

export const LINES: Line[] = [
  { code: "03-300", description: "Slab-on-grade concrete", unit: "CY", bidQty: 120, unitCents: 18500, installedQty: 134 },
  { code: "06-100", description: "Wall framing lumber", unit: "LF", bidQty: 4800, unitCents: 410, installedQty: 4550 },
  { code: "07-210", description: "Batt insulation", unit: "SF", bidQty: 9200, unitCents: 135, installedQty: 3100 },
  { code: "09-290", description: "Drywall sheets, 4x8", unit: "SHEET", bidQty: 610, unitCents: 3900, installedQty: 668 },
  { code: "08-110", description: "Interior doors", unit: "EA", bidQty: 42, unitCents: 38500, installedQty: 40 },
  { code: "26-050", description: "Duplex electrical outlets", unit: "EA", bidQty: 210, unitCents: 9200, installedQty: 188 },
];

export const ORDERS: Order[] = [
  { code: "03-300", quantity: 8, status: "approved", note: "Added 8 CY for thickened slab edge at the garage.", readBy: "seed data" },
];

export const SAMPLES: { label: string; note: string }[] = [
  { label: "Drywall overrun", note: "Owner moved the hall closet and added a pantry on units 3 and 4. Hung 58 extra sheets of drywall." },
  { label: "Added outlets", note: "Per owner walk-through, add 14 outlets in the kitchens, two more circuits." },
  { label: "Deleted doors", note: "Designer deleted 3 interior doors in unit 2, now open cased openings." },
  { label: "No quantity", note: "Framer says we need a bunch more lumber for the stair wall, will confirm later." },
  { label: "Wrong unit", note: "Poured another 200 square feet of slab concrete behind unit 1." },
];
