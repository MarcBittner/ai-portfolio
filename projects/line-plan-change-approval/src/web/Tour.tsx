import { useEffect } from "react";

const STEPS = [
  ["ask", "Press Ask the assistant. The first request is already chosen."],
  ["changes", "Say yes to one change. A change that needs others says so, and the rest are worked out again."],
  ["record", "Press Undo this request. Everything it changed goes back, and the record keeps both."],
  ["sentence", "Tick the extra sentence and run again, then compare the 40 test requests."],
];

export function Tour({ step, setStep }: { step: number; setStep: (n: number | null) => void }) {
  const [target, text] = STEPS[step - 1];
  useEffect(() => { document.getElementById(target)?.scrollIntoView({ behavior: "smooth", block: "start" }); }, [target]);
  return (
    <aside className="tour" aria-live="polite">
      <p><b>Step {step} of 4.</b> {text}</p>
      <div>
        {step > 1 && <button onClick={() => setStep(step - 1)}>Back</button>}
        <button className="yes" onClick={() => setStep(step === 4 ? null : step + 1)}>{step === 4 ? "Close tour" : "Next"}</button>
      </div>
    </aside>
  );
}
