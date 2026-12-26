import { addWeeks, type Inputs, type System } from "./model";

const row = (
  name: string, need: System["need"], lead: number, gated: boolean, weeks: [number, number, number, number], after: string[],
  licence: number, services: number, exitFee: number | null, stopgap: string, stopgapCost: number, stopgapWeeks: number, loss: number,
): System => ({
  name, need, lead, gated, choose: weeks[0], build: weeks[1], validate: weeks[2], train: weeks[3], after,
  licence, services, exitFee, stopgap, stopgapCost, stopgapWeeks, loss,
});

const SYSTEMS: System[] = [
  row("Single sign-on and access reviews", "sox", 12, false, [3, 9, 0, 2], [], 90_000, 120_000, null, "Access reviews by hand", 6_000, 20, 20_000),
  row("Finance system (ERP)", "sox", 2, false, [8, 22, 6, 4], ["Single sign-on and access reviews"], 240_000, 620_000, null, "Outside accountants keep the books", 25_000, 26, 60_000),
  row("Quality documents and training (eQMS)", "inspection", 20, false, [8, 14, 6, 4], [], 130_000, 210_000, null, "Paper procedures with wet signatures", 18_000, 16, 90_000),
  row("Submission publishing (RIM)", "submission", 8, true, [6, 12, 6, 3], [], 260_000, 380_000, 30_000, "A publishing agency files for us", 45_000, 30, 400_000),
  row("Electronic batch records", "inspection", 2, true, [8, 26, 12, 4], [], 700_000, 1_600_000, 150_000, "Paper batch records, checked twice", 60_000, 26, 500_000),
  row("Customer master data", "launch", 36, true, [6, 16, 0, 2], [], 180_000, 320_000, null, "Lists kept by hand", 4_000, 30, 20_000),
  row("Field force CRM with sample tracking", "launch", 6, true, [10, 20, 8, 6], ["Customer master data"], 520_000, 680_000, 70_000, "Reps start without samples", 110_000, 8, 350_000),
  row("Serial numbers and product tracing", "launch", 8, true, [10, 30, 10, 4], [], 420_000, 900_000, 50_000, "", 0, 0, 1_500_000),
  row("Promotional material review", "launch", 14, true, [4, 8, 4, 2], [], 110_000, 90_000, 10_000, "Review by email with signed PDFs", 9_000, 26, 40_000),
];

export function sample(monday: string): Inputs {
  const at = (w: number) => addWeeks(monday, w);
  return {
    dates: { lock: at(26), readout: at(30), submission: at(48), inspection: at(62), approval: at(82), launch: at(86), sox: at(50) },
    chance: 0.6,
    seats: 1,
    seatPrice: 220_000,
    systems: structuredClone(SYSTEMS),
    forced: {},
  };
}
