import { renew } from "./billing";

check("A renewal takes the money once", () => {
  const taken: number[] = [];
  const card = { charge: (cents: number) => { taken.push(cents); return "paid" as const; } };
  const after = renew({ patient: "Omar", status: "active", nextShipDay: 1 }, 17900, card);
  same(after.status, "active", "status");
  same(taken, [17900], "charges");
});
