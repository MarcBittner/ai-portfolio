import { useRef, useState } from "react";
import { audit, type Finding } from "./a11y";
import { Button } from "./ds";
import { decide, releaseVerdict, type Candidate } from "./gate";
import { STORIES } from "./stories";

export function Gate() {
  const [broken, setBroken] = useState<Record<string, boolean>>({});
  const [findings, setFindings] = useState<Record<string, Finding[]> | null>(null);
  const stage = useRef<HTMLDivElement>(null);

  const candidates: Candidate[] = STORIES.map((s) => ({
    id: s.id,
    title: s.title,
    broken: !!broken[s.id],
  }));

  const runGate = async () => {
    const out: Record<string, Finding[]> = {};
    for (const s of STORIES) {
      const el = stage.current!.querySelector<HTMLElement>(`[data-story="${s.id}"]`)!;
      out[s.id] = await audit(el, { contrast: navigator.userAgent.indexOf("jsdom") < 0 });
    }
    setFindings(out);
  };

  const rows = findings ? decide(candidates, findings) : null;
  const verdict = rows ? releaseVerdict(rows) : null;

  return (
    <div>
      <p className="note">
        A release candidate is every shared component at once. Tick a component to swap in a
        hand-written replacement, as a rushed pull request might, then run the gate: axe-core audits
        each component in this browser and one violation holds the release.
      </p>
      <fieldset>
        <legend>Changes in this candidate</legend>
        {STORIES.map((s) => (
          <label key={s.id} className="check">
            <input
              type="checkbox"
              checked={!!broken[s.id]}
              onChange={(e) => {
                setBroken({ ...broken, [s.id]: e.target.checked });
                setFindings(null);
              }}
            />{" "}
            {s.title}: use the hand-written version
          </label>
        ))}
      </fieldset>
      <div className="row">
        <Button onClick={runGate}>Run release gate</Button>
      </div>
      <div ref={stage} className="gate-stage">
        {STORIES.map((s) => (
          <div key={s.id} data-story={s.id}>
            {s.render(!!broken[s.id])}
          </div>
        ))}
      </div>
      {rows && (
        <div role="status" data-testid="gate-result">
          <table>
            <thead>
              <tr>
                <th scope="col">Component</th>
                <th scope="col">Violations</th>
                <th scope="col">Verdict</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id}>
                  <th scope="row">{r.title}</th>
                  <td>{r.violations.join(", ") || "none"}</td>
                  <td className={r.verdict === "ship" ? "pass" : "fail"}>{r.verdict}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className={verdict === "ship" ? "pass" : "fail"}>
            Release: <strong>{verdict === "ship" ? "ship" : "hold"}</strong>
          </p>
        </div>
      )}
    </div>
  );
}
