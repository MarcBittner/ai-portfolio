import type { Change } from "./types";

/** Seven small pairs a reader can check by hand: every change town gains one $39 buyer who stays. */
export function example(): { change: Change; towns: string; billing: string; answers: string } {
  const change: Change = { id: "yours", name: "My change", product: "Featured listing", billing: "monthly", offerPrice: null, firstMonth: "2026-08", runCost: 0, ask: "ship" };
  const towns = ["town,pair,arm,slots_filled_before"], billing = ["id,date,town,business,product,type,amount"], answers = ["business,answer"];
  for (let p = 1; p <= 7; p++) {
    for (const arm of ["change", "holdout"]) {
      const town = `${arm === "change" ? "Upper" : "Lower"} Test ${p}`;
      towns.push(`${town},${p},${arm},${40 + p}`);
      const buyers = [["plumber", 6], ...(arm === "change" ? [["bakery", 8]] : [])] as [string, number][];
      for (const [who, from] of buyers) {
        const id = `${who}-${arm[0]}${p}`;
        answers.push(`${id},${who === "plumber" ? "steady calls all year" : "regular customers every week"}`);
        for (let m = from; m <= 10; m++) billing.push(`${id}-${m},2026-${String(m).padStart(2, "0")}-05,${town},${id},Featured listing,charge,39.00`);
      }
    }
  }
  return { change, towns: towns.join("\n"), billing: billing.join("\n"), answers: answers.join("\n") };
}
