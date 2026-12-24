import type { Act } from "./api";
import { buttons } from "./Live";
import { canAct, hint, type Hint } from "./logic";
import type { Fleet } from "./types";

const steps = [
  { title: "Read the verdict", at: "check" },
  { title: "Apply it as written", at: "live" },
  { title: "Recover", at: "live" },
  { title: "Do it in the safe order", at: "live" },
  { title: "Take it with you", at: "take" },
];

export function Tour({ step, go, fleet, you, busy, act }: { step: number; go(step: number): void; fleet: Fleet | null; you: string; busy: boolean; act: Act }) {
  const h: Hint =
    step === 1 ? { text: "Somebody only renamed the users. Terraform updates each user in place, which looks harmless. But the field user of an access key cannot change, so each key is replaced and the old one destroyed. The panel shows the line of the plan that says so.", done: true }
    : step === 5 ? { text: "The two Terraform changes, the CI step, the alert rules, and the change record with the proof for each key.", done: true }
    : hint(step, fleet);
  const others = fleet?.lock && fleet.lock.holder !== you;
  const action = h.action && h.action in buttons ? (h.action as keyof typeof buttons) : null;
  return (
    <aside className="tour" aria-label="3-minute tour">
      <div className="row">
        <b className="grow">{step} of 5. {steps[step - 1].title}</b>
        <button onClick={() => go(0)} aria-label="Close the tour">Close</button>
      </div>
      <p aria-live="polite">{others && step > 1 && step < 5 ? `${fleet!.lock!.holder} is using the fleet. You can watch. ` : ""}{h.text}</p>
      <div className="row">
        {action && <button className="main" disabled={busy || !canAct(fleet, you)} onClick={() => void act(buttons[action].call, buttons[action].body)}>{buttons[action].text}</button>}
        <button disabled={step === 1} onClick={() => go(step - 1)}>Back</button>
        <button className={h.done && !action ? "main" : ""} onClick={() => go(step === 5 ? 0 : step + 1)}>{step === 5 ? "Finish" : "Next"}</button>
      </div>
    </aside>
  );
}

export const placeOf = (step: number) => steps[step - 1].at;
