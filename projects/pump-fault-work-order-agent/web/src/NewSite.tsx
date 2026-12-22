import { useEffect, useState } from "react";
import { call, type PackCheck } from "./api";

export function NewSite({ siteId }: { siteId: string }) {
  const [text, setText] = useState("");
  const [result, setResult] = useState<PackCheck | null>(null);
  useEffect(() => { call(`/api/sites/${siteId}/pack`).then((p) => setText(JSON.stringify(p, null, 1))); }, [siteId]);
  return (
    <main className="page">
      <h2>A new plant is one file, not a new application</h2>
      <p>The site pack lists equipment, how it is connected, the sensors and the records. The agents and screens stay the same.
        Below is the pack for this site. Change a tag or a limit and check it. Nothing is saved.</p>
      <textarea aria-label="Site pack" spellCheck={false} value={text} onChange={(e) => { setText(e.target.value); setResult(null); }} />
      <div className="row">
        <button onClick={() => call<PackCheck>("/api/check-pack", { text }).then(setResult)}>Check site pack</button>
      </div>
      {result && (
        <section className="card" role="status">
          <h3>{result.ok ? "Pack is valid. Every alarm produces a draft:" : "Fix these before loading:"}</h3>
          <ul>{(result.ok ? result.results! : result.problems).map((r) => <li key={r}>{r}</li>)}</ul>
        </section>
      )}
    </main>
  );
}
