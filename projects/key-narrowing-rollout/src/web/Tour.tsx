import { useEffect, useState } from "react";
import { call } from "./api.ts";
import { Act } from "./parts.tsx";

const STEPS: { title: string; key: string; at: string; text: string; before?: () => Promise<unknown> }[] = [
  { title: "Narrow the first key", key: "ci-publish-2022", at: "did", text: "This key can do 158 things and did 8. The proposal below keeps those and nothing else." },
  { title: "Test it on later history", key: "year-end-report", at: "later", text: "The next 30 days were kept back. This report ran once, on 20 November. The tool does not hide it. Press Keep it or Leave it out." },
  { title: "Watch live calls", key: "preview-bot", at: "live", text: "Press Watch live calls. The next preview has a new number, so a list would refuse it. Then press Allow names that start with pr-.", before: () => call("/api/watch-ready", {}) },
  { title: "Lose a gateway's reports", key: "nightly-sync", at: "live", text: "Press Stop reports from gateway B and wait some seconds. The switch is blocked and says why. Start it again: the count closes." },
  { title: "Switch it on, and let it go back", key: "nightly-sync", at: "live", text: "When 20 seconds are watched, press Narrow it now, then The owner changes the job. One call is refused, nothing is written, and the key goes back by itself." },
  { title: "Leak the key", key: "ci-publish-2022", at: "leak", text: "Press Leak the key, then Revoke. The table shows which attacks worked, and the time until each gateway refused." },
];

export function Tour({ step, go }: { step: number; go: (n: number | null) => void }) {
  const s = STEPS[step]!, [full, setFull] = useState("");
  useEffect(() => {
    location.hash = `#/key/${s.key}`;
    let tries = 0;
    const t = setInterval(() => { const el = document.getElementById(s.at); if (el && location.hash.endsWith(s.key)) { el.scrollIntoView({ behavior: "smooth", block: "start" }); clearInterval(t); } else if (++tries > 40) clearInterval(t); }, 100);
    return () => clearInterval(t);
  }, [s]);
  const next = STEPS[step + 1];
  return (
    <aside className="tour" aria-label="Tour">
      <div><b>{step + 1} of {STEPS.length}. {s.title}</b><p>{s.text}{s.before && (full ? <span className="error"> {full} The last step needs no place.</span> : " The other ready keys are being watched too.")}</p></div>
      <div className="row">
        {step > 0 && <button onClick={() => go(step - 1)}>Back</button>}
        {next ? <Act main run={async () => { setFull(""); try { await next.before?.(); } catch (e) { setFull((e as Error).message); } go(step + 1); }}>Next</Act> : <button className="main" onClick={() => { go(null); location.hash = "#/"; }}>Finish</button>}
        {next && <button className="link" onClick={() => go(null)}>End the tour</button>}
      </div>
    </aside>
  );
}
