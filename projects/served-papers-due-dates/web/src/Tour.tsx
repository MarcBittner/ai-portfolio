import { useEffect } from "react";

export const STEPS = [
  { at: "papers", text: "This is what came in: one email and two attachments. Open any of them, then press Find the dates." },
  { at: "stopped", text: "The AI's own date was wrong by three days. Code counted again, so the wrong day never reached the list." },
  { at: "menu", text: "Pick what arrives next. Only the dates that move lose their approval." },
  { at: "firm", text: "Press Signed in to see the same case as the other firm. It sees nothing of yours." },
];

export function Tour({ step, next, close }: { step: number; next: () => void; close: () => void }) {
  useEffect(() => {
    const target = document.getElementById(STEPS[step].at);
    target?.classList.add("shown");
    target?.scrollIntoView({ block: "center" });
    return () => target?.classList.remove("shown");
  }, [step]);
  const last = step === STEPS.length - 1;
  return (
    <aside className="tour" aria-live="polite">
      <p><strong>Step {step + 1} of {STEPS.length}.</strong> {STEPS[step].text}</p>
      <div>
        {!last && <button onClick={close}>Close</button>}
        <button className="main" onClick={last ? close : next}>{last ? "Finish and close" : "Next"}</button>
      </div>
    </aside>
  );
}
