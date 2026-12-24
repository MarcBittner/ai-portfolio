import type { Run } from "./api";

interface Actions { why: () => void; rules: () => void; stop: () => void; blank: () => void; decide: () => void; versions: () => void }
type Step = { title: string; text: string; buttons: [string, keyof Actions][] };

const STEPS: Step[] = [
  { title: "See why", buttons: [["Open P-014", "why"]],
    text: "P-014 earns 3,206.67 a month on the current supplier and 3,806.67 on the new one, and the answer turns from no to yes. The one cause: twelve deposits of 600.00 called TRANSFER FROM SAVINGS. The savings account is missing in the new file, so half of each transfer is gone and the rest looks like income." },
  { title: "Switch on the three rules", buttons: [["Switch on and compare again", "rules"], ["Stop the calculator", "stop"]],
    text: "A real run starts. While it counts, stop the calculator: the Python process is killed, a new one takes over the people who are not done, and nobody is counted twice." },
  { title: "Blank, not wrong", buttons: [["Open P-090", "blank"]],
    text: "The bank gives the new supplier only 180 days for this person. Pay from 180 days divided by twelve months would look like half the income. The tool shows no number and says why: 180 of 330 days needed." },
  { title: "Decide", buttons: [["Go to Decide", "decide"]],
    text: "Press Switch for those who match. You get a list to load: who moves, who stays with the current supplier, one reason each, and the exact version of the rules and definitions." },
  { title: "Compare two versions of a definition", buttons: [["Open P-052", "versions"]],
    text: "Same person, same supplier, two versions of the window. P-052 falls from 3,706.67 to 3,206.67 because a bonus of 6,000.00 on 10 December 2025 is inside one window and outside the other. Edit v2 and compare again." },
];

export function Tour({ at, go, run, actions }: { at: number; go: (n: number | null) => void; run: Run | null; actions: Actions }) {
  const step = STEPS[at]!;
  const running = run?.state === "running" && !run.shared;
  const blocked = (a: keyof Actions) => (a === "stop" ? !running : a === "rules" ? running : false);
  return (
    <aside className="tour" aria-label="Tour">
      <p><strong>Step {at + 1} of {STEPS.length}: {step.title}.</strong> {step.text}{running && at === 1 ? ` ${run.done} of ${run.total} people done.` : ""}</p>
      <div className="row">
        {step.buttons.map(([text, a]) => <button key={a} disabled={blocked(a)} onClick={actions[a]}>{text}</button>)}
        <button className="quiet" disabled={at === 0} onClick={() => go(at - 1)}>Back</button>
        <button className="quiet" onClick={() => go(at + 1 < STEPS.length ? at + 1 : null)}>{at + 1 < STEPS.length ? "Next" : "End the tour"}</button>
        {at + 1 < STEPS.length && <button className="link" onClick={() => go(null)}>Close</button>}
      </div>
    </aside>
  );
}
