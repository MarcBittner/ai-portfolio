import { useState } from "react";
import { checkPlan, LIMITS } from "./check";
import type { Plan } from "./types";

export function YourData({ plan, change }: { plan: Plan; change: (p: Plan) => boolean }) {
  const [text, setText] = useState(() => JSON.stringify(plan, null, 2));
  const [errors, setErrors] = useState<string[]>([]);

  const use = () => {
    let raw: unknown;
    try { raw = JSON.parse(text); } catch (e) { setErrors([`This is not valid JSON: ${(e as Error).message}`]); return; }
    const r = checkPlan(raw);
    setErrors(r.errors);
    if (r.plan) change(r.plan);
  };
  const open = async (file?: File) => {
    if (!file) return;
    if (file.size > 200_000) { setErrors(["The file is larger than 200 KB."]); return; }
    setText(await file.text());
    setErrors([]);
  };
  const download = () => {
    const url = URL.createObjectURL(new Blob([JSON.stringify(plan, null, 2)], { type: "application/json" }));
    const a = Object.assign(document.createElement("a"), { href: url, download: "promise-plan.json" });
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };

  return (
    <section>
      <h2>Plan with your own pieces and promises</h2>
      <p className="soft">This is the current plan. Change names, days and dates, or paste your own, then press "Use this plan". Up to {LIMITS.pieces} pieces, {LIMITS.promises} promises and {LIMITS.weeks} weeks. The file is read in your browser and not sent anywhere.</p>
      <div className="row">
        <label className="file">Open a file <input type="file" accept=".json,application/json" onChange={(e) => { open(e.target.files?.[0]); e.target.value = ""; }} /></label>
        <button onClick={download}>Download current plan</button>
      </div>
      <label><span className="hidden">Plan as JSON</span><textarea className="json" rows={24} spellCheck={false} value={text} onChange={(e) => setText(e.target.value)} /></label>
      {errors.length > 0 && <div className="error" role="alert"><strong>The plan was not used.</strong><ul>{errors.slice(0, 12).map((e, i) => <li key={i}>{e}</li>)}</ul></div>}
      <button className="main" onClick={use}>Use this plan</button>
      <h3>What the fields mean</h3>
      <div className="scroll">
        <table>
          <tbody>
            <tr><th>kind</th><td>proper, quick or hand. Each piece has exactly one proper way.</td></tr>
            <tr><th>days</th><td>Build days this way takes.</td></tr>
            <tr><th>load</th><td>Hand work in days a week, for each live customer who uses it.</td></tr>
            <tr><th>undo, undoPer</th><td>Days to replace it with the proper way, plus days for each customer. Both 0 means it is good enough to keep.</td></tr>
            <tr><th>oneWay</th><td>The reason why this way can never be repaired. The planner will not take it by itself.</td></tr>
            <tr><th>after</th><td>Ids of the pieces this one rests on.</td></tr>
            <tr><th>words</th><td>Your own words for the piece, used to find it in a note.</td></tr>
            <tr><th>strict, by</th><td>On a need: the customer accepts only the proper way, or gets this part on a later date.</td></tr>
          </tbody>
        </table>
      </div>
    </section>
  );
}
