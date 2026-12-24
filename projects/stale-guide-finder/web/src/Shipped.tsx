import { useRef, useState } from "react";
import type { Desk } from "./App";
import { Source } from "./Source";
import type { Change } from "./types";

export default function Shipped({ result, work }: Desk) {
  const [open, setOpen] = useState<string | null>(
    result.changes.find((c) => !c.announced)?.id ?? null,
  );
  const [silentOnly, setSilentOnly] = useState(false);
  const proof = useRef<HTMLElement>(null);
  const show = (id: string) => {
    setOpen(id);
    // On a narrow screen the two versions sit below the table, out of sight.
    if (matchMedia("(max-width: 1180px)").matches)
      requestAnimationFrame(() => proof.current?.scrollIntoView({ block: "start" }));
  };
  const rows = result.changes.filter((c) => !silentOnly || !c.announced);
  const chosen = rows.find((c) => c.id === open) ?? null;
  const notice = work.versions.slice(1).map((v) => v.notice).filter(Boolean).join("\n");

  return (
    <div className="shipped">
      <section className="card">
        <h2>
          What changed between {result.first} and {result.live}
        </h2>
        <p>
          Read from the solution files, then compared with what the developers announced. Select a
          change to see both versions.
        </p>
        <label className="tick">
          <input type="checkbox" checked={silentOnly} onChange={(e) => setSilentOnly(e.target.checked)} />
          Only changes missing from the notice
        </label>
        <div className="scroll">
          <table className="stack">
            <thead>
              <tr>
                <th scope="col">Change</th>
                <th scope="col">Kind</th>
                <th scope="col">Since</th>
                <th scope="col">In the notice</th>
                <th scope="col">Effect on the guides</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((c) => (
                <tr key={c.id} className={c.id === open ? "on" : ""}>
                  <td>
                    <button className="link" aria-pressed={c.id === open} onClick={() => show(c.id)}>
                      {c.title}
                    </button>
                  </td>
                  <td data-name="Kind">{c.group}</td>
                  <td data-name="Since">{c.since}</td>
                  <td data-name="In the notice">{!notice ? "No notice" : c.announced ? "Yes" : <strong className="late">No</strong>}</td>
                  <td data-name="Effect">{effect(c)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {result.ignored.length > 0 && (
          <p className="small">Layout only, no effect on a guide: {result.ignored.join("; ")}.</p>
        )}
      </section>
      <aside ref={proof}>
        {chosen && (
          <section className="card">
            <h2>{chosen.title}</h2>
            <Source at={chosen.before} what={`Release ${result.first}`} />
            <Source at={chosen.after} what={`Release ${result.live}, live`} />
          </section>
        )}
        <section className="card">
          <h2>What the notice said</h2>
          <pre className="plain">{notice || "No change notice was given."}</pre>
        </section>
      </aside>
    </div>
  );
}

function effect(c: Change): string {
  const parts = [];
  if (c.held) parts.push("on hold, screen and flow disagree");
  if (c.sentences) parts.push(`${c.sentences} ${c.sentences === 1 ? "sentence" : "sentences"} to correct`);
  if (c.missing_in.length) parts.push(`to settle in ${c.missing_in.join(", ")}`);
  const text = parts.join("; ") || "nothing left to do";
  return text[0].toUpperCase() + text.slice(1);
}
