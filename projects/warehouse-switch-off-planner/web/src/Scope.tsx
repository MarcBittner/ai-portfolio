import { CopyButton } from "./Owners";
import type { Plan, Terms } from "./types";
import { csv, many, scope } from "./view";

function save(name: string, type: string, text: string) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function Scope({ plan, terms }: { plan: Plan; terms: Terms }) {
  const text = scope(plan, terms);
  return (
    <section>
      <h2>Scope sheet for the delivery team</h2>
      {plan.waiting.length > 0 && <p className="alarm">Not ready to sign: {many(plan.waiting.length, "table")} {plan.waiting.length === 1 ? "waits" : "wait"} for an owner. <a href="#owners">Go to the owners</a></p>}
      {Object.keys(plan.lost).length > 0 && <p className="alarm">Do not hand this over: {many(Object.keys(plan.lost).length, "table")} would be lost, because only {many(plan.window.length, "month")} of the log {plan.window.length === 1 ? "is" : "are"} in use. <a href="#plan">Go to the plan</a></p>}
      <div className="do"><CopyButton text={text} label="Copy the text" />
        <button onClick={() => save("scope.txt", "text/plain", text)}>Save as text</button>
        <button onClick={() => save("tables.csv", "text/csv", csv(plan))}>Save the table list (CSV)</button></div>
      <pre className="sheet">{text}</pre>
    </section>
  );
}
