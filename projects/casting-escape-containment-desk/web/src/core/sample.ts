import type { Blade, Dataset, Inspection, Settings } from "./types";

export const SHRINKAGE = "Subsurface shrinkage";

export const SAMPLE_SETTINGS: Settings = {
  mode: SHRINKAGE, oneIn: 4, wrongCallPct: 10, station: "CT-1", hours: 8, hoursPerBlade: 0.5, removed: [],
};

const POURED = ["11-30", "12-01", "12-02", "12-03", "12-04", "12-07", "12-08"];
const XRAYED = ["12-07", "12-08", "12-09", "12-10", "12-11", "12-14", "12-15"];
const CUSTOMER = ["Turbine customer A", "Turbine customer B"];

/** How many of the eight blades poured in each run have already shipped. */
const SHIPPED = { F1: [8, 8, 8, 4, 0, 0, 0], F2: [6, 6, 6, 4, 2, 0, 0] };

export function sample(): Dataset {
  const blades: Blade[] = [];
  const inspections: Inspection[] = [];
  POURED.forEach((_, day) => {
    (["F1", "F2"] as const).forEach((furnace, f) => {
      const run = (f + 1) * 100 + day + 1;
      const pour = day * 2 + f;
      for (let n = 1; n <= 8; n++) {
        const serial = `${run}-${n}`;
        const shipped = n <= SHIPPED[furnace][day];
        blades.push({
          serial, part: n <= 5 ? "RB-118" : "RB-240", heat: `H-${71 + Math.floor(day / 2)}`, shell: `SH-${41 + day}`,
          furnace, run, hip: `HIP-${21 + Math.floor(pour / 3)}`, heat_treat: `HT-${61 + Math.floor((pour + 1) / 2)}`,
          location: shipped ? "shipped" : "in_house", customer: shipped ? CUSTOMER[day % 2] : "",
          reported: serial === "204-3",
        });
        const at = `2026-${XRAYED[day]} ${String(9 + Math.floor(n / 2)).padStart(2, "0")}:${n % 2 ? "30" : "00"}`;
        inspections.push(
          { serial, station: furnace === "F1" ? "XR-2" : "XR-1", at, after: "heat_treat", result: "accept" },
          { serial, station: "FPI-1", at: `2026-${XRAYED[day]} 15:${10 + n}`, after: "heat_treat", result: "accept" },
        );
      }
    });
  });
  const daily = (station: string) => XRAYED.map((d) => ({ station, at: `2026-${d} 07:00`, result: "pass" as const }));
  return {
    blades, inspections,
    checks: [
      ...daily("XR-1"), ...daily("FPI-1"),
      { station: "XR-2", at: "2026-12-07 07:00", result: "pass" },
      { station: "XR-2", at: "2026-12-10 07:00", result: "pass" },
      { station: "CT-1", at: "2026-12-18 07:00", result: "pass" },
    ],
    capability: [
      { station: "XR-1", mode: SHRINKAGE, hits: 29, trials: 29 },
      { station: "XR-2", mode: SHRINKAGE, hits: 45, trials: 46 },
      { station: "CT-1", mode: SHRINKAGE, hits: 59, trials: 59 },
      { station: "XR-1", mode: "Ceramic inclusion", hits: 46, trials: 46 },
      { station: "XR-2", mode: "Ceramic inclusion", hits: 40, trials: 46 },
      { station: "CT-1", mode: "Ceramic inclusion", hits: 29, trials: 29 },
      { station: "FPI-1", mode: "Heat-treat crack", hits: 59, trials: 61 },
      { station: "CT-1", mode: "Heat-treat crack", hits: 20, trials: 29 },
    ],
    causes: [
      { mode: SHRINKAGE, step: "shell" }, { mode: SHRINKAGE, step: "furnace" }, { mode: SHRINKAGE, step: "hip" },
      { mode: "Ceramic inclusion", step: "heat" }, { mode: "Ceramic inclusion", step: "shell" },
      { mode: "Heat-treat crack", step: "heat_treat" },
    ],
    orders: [
      { id: "SO-501", customer: CUSTOMER[0], part: "RB-118", qty: 12, late_cost: 48000, released: false },
      { id: "SO-502", customer: CUSTOMER[1], part: "RB-240", qty: 10, late_cost: 31000, released: false },
      { id: "SO-503", customer: CUSTOMER[1], part: "RB-118", qty: 14, late_cost: 40000, released: false },
      { id: "SO-504", customer: CUSTOMER[0], part: "RB-240", qty: 9, late_cost: 22000, released: false },
    ],
  };
}
