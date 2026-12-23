import { cellName, display } from "../shared/sheet.js";
import type { Task } from "../shared/types.js";

export function ArtifactView({ task, flagged, onPick }: { task: Task; flagged: Set<string>; onPick: (where: string) => void }) {
  const a = task.artifact;
  if (a.kind === "spreadsheet") {
    return (
      <div className="scroll">
        <table className="sheet">
          <thead>
            <tr>
              <th />
              {a.rows[0]!.map((_, c) => (
                <th key={c}>{String.fromCharCode(65 + c)}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {a.rows.map((row, r) => (
              <tr key={r}>
                <th>{r + 1}</th>
                {row.map((raw, c) => {
                  const name = cellName(r, c);
                  return (
                    <td key={c} className={flagged.has(name) ? "flag" : ""}>
                      <button className="cell" onClick={() => onPick(name)} aria-label={`cell ${name}`}>
                        {display(a.rows, r, c)}
                        {typeof raw === "string" && raw.startsWith("=") && <code>{raw}</code>}
                      </button>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  }
  const parts =
    a.kind === "document"
      ? a.blocks.map((b) => ({ id: b.id, title: b.heading, body: <p>{b.text}</p> }))
      : a.slides.map((s) => ({
          id: s.id,
          title: s.title,
          body: (
            <ul>
              {s.bullets.map((b) => (
                <li key={b}>{b}</li>
              ))}
            </ul>
          ),
        }));
  return (
    <div className={a.kind}>
      {parts.map((p) => (
        <section key={p.id} className={flagged.has(p.id) ? "part flag" : "part"}>
          <button className="where" onClick={() => onPick(p.id)}>
            {p.id}
          </button>
          <h4>{p.title}</h4>
          {p.body}
        </section>
      ))}
    </div>
  );
}
