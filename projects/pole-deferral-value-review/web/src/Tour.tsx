import { useState } from "react";

interface Props { go: (tab: string) => void; start: () => void; close: () => void }

export function Tour({ go, start, close }: Props) {
  const [step, setStep] = useState(0);
  const steps: [string, string, string, () => void][] = [
    ["Join the files", "The three files are read, joined and checked. Then look at Not matched: each row says why. Fix one with a Use button and watch the bars.", "Start the review", () => { start(); go("unmatched"); }],
    ["Open pole 0412", "Every load at its height, and the strength left at the ground. Move Wind up until the factor drops below the limit.", "Open pole 0412", () => go("pole/0412")],
    ["Settle a doubt", "The first card is pole 1187. Type 30.5 and press Record measurement. The pole gets a decision and its money moves.", "Open Measure first", () => go("measure")],
    ["Find work nobody stopped", "Press Mark orders stopped for one district. Used value rises. Proven does not change.", "Open the open orders", () => go("still_open")],
    ["Hold the value review", "Set the discount rate to 9 and press Change the discount rate. Signed quarters keep their numbers and show what they are restated by. Then download the workbook.", "Open the value review", () => go("review")],
  ];
  const [title, text, label, show] = steps[step];
  return (
    <aside className="tour" aria-label="Tour">
      <p><b>{step + 1} of {steps.length}. {title}.</b> {text}</p>
      <div className="row">
        <button onClick={show}>{label}</button>
        {step > 0 && <button className="second" onClick={() => setStep(step - 1)}>Back</button>}
        {step < steps.length - 1 && <button className="second" onClick={() => setStep(step + 1)}>Next step</button>}
        <button className="link" onClick={close}>Close the tour</button>
      </div>
    </aside>
  );
}
