import { useState } from "react";

interface Props { go: (tab: string) => void; start: () => void; close: () => void }

export function Tour({ go, start, close }: Props) {
  const [step, setStep] = useState(0);
  const steps: [string, string, string, () => void][] = [
    ["Join the files", "The three files are read, joined and checked. The counts appear at the top.", "Start the review", () => { scrollTo({ top: 0 }); start(); }],
    ["Fix a match", "The first order says pole 0734 but lies at pole 0733. Press Use 0733. The green line says what moved.", "Open Not matched", () => go("unmatched")],
    ["Open pole 0412", "Every load at its height, and the strength left at the ground. Move Wind up until the factor drops below the limit.", "Open pole 0412", () => go("pole/0412")],
    ["Settle a doubt", "The first card is pole 1187. Type 30.5 and press Record measurement. The pole gets a decision and its money moves.", "Open Measure first", () => go("measure")],
    ["Find work nobody stopped", "Press Mark orders stopped for River. More orders are stopped. Proven does not change.", "Open the list", () => go("still_open")],
    ["Hold the value review", "Set the discount rate to 9 and change it. Signed quarters keep their numbers and say what they are restated by. Then download the workbook.", "Open the review", () => go("review")],
  ];
  const [title, text, label, show] = steps[step];
  return (
    <aside className="tour" aria-label="Tour">
      <p><b>{step + 1} of {steps.length}. {title}.</b> {text}</p>
      <div className="row">
        <button onClick={show}>{label}</button>
        {step > 0 && <button className="second" onClick={() => setStep(step - 1)}>Back</button>}
        {step < steps.length - 1 && <button className="second" onClick={() => setStep(step + 1)}>Next</button>}
        <button className="link" onClick={close}>{step < steps.length - 1 ? "Close" : "End the tour"}</button>
      </div>
    </aside>
  );
}
