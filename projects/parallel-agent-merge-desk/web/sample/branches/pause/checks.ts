import { CREDITS } from "./discounts";
import { dueToShip } from "./refill";
import { pause, resume } from "./subscription";

const ines = { patient: "Ines", status: "active" as const, nextShipDay: 10 };

check("A paused patient gets no shipment", () => {
  const sent = dueToShip([pause(ines)], 12);
  if (sent.length) fail(`${sent.join(", ")} paused the plan and is still sent medication on day 12.`);
});

check("Shipments start again when the patient comes back", () => {
  const back = resume(pause(ines), 40);
  same(dueToShip([back], 42), ["Ines"], "patients shipped to on day 42");
});

check("Coming back early does not bring the next shipment forward", () => {
  const omar = { patient: "Omar", status: "active" as const, nextShipDay: 28 };
  const back = resume(pause(omar), 3);
  same(back.nextShipDay, 28, "next shipping day");
});

check("A patient who comes back gets $30 off", () => {
  same(CREDITS.welcomeBack, 3000, "credit in cents");
});
