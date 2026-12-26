import { renew } from "./billing";

check("When the bank's answer is lost, the renewal is tried again and the money is taken once", () => {
  let calls = 0;
  const taken = new Map<string, number>();
  const card = {
    // The bank takes the money the first time, but its answer never arrives. It ignores a repeated key.
    charge: (cents: number, key?: string) => {
      calls += 1;
      taken.set(key ?? "call-" + calls, cents);
      return calls === 1 ? "timeout" as const : "paid" as const;
    },
  };
  const after = renew({ patient: "Omar", status: "active", nextShipDay: 1 }, 17900, card);
  same(after.status, "active", "status after the second try");
  if (taken.size !== 1) fail(`Omar's card is charged ${taken.size} times for one renewal.`);
});
