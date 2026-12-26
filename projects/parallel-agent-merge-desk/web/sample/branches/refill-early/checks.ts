import { dueToShip } from "./refill";

const sub = (patient: string, status: "active" | "past_due" | "cancelled", nextShipDay: number) => ({ patient, status, nextShipDay });

check("Medication leaves three days before it is due", () => {
  same(dueToShip([sub("Omar", "active", 13), sub("Lena", "active", 14)], 10), ["Omar"], "patients shipped to");
});

check("A late payment does not interrupt treatment", () => {
  same(dueToShip([sub("Noor", "past_due", 10)], 10), ["Noor"], "patients shipped to");
});
