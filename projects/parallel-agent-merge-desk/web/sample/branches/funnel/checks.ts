import { intakeEvent } from "./events";

check("The intake event says which state and which ad a visitor came from", () => {
  const e = intakeEvent(2, { state: "Ohio", heardFrom: "podcast", currentWeight: "212" });
  same([e.step, e.state, e.heardFrom], [2, "Ohio", "podcast"], "step, state and source");
});
