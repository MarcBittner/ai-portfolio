import { useEffect, useState } from "react";
import * as api from "./api";
import type { Desk } from "./App";
import { pieces } from "./view";

export default function Note({ work, busy, attempt }: Desk) {
  const [text, setText] = useState<string | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    let stale = false;
    api.releaseNote(work).then(
      (t) => !stale && setText(t),
      (e: Error) => !stale && setError(e.message),
    );
    return () => {
      stale = true;
    };
  }, [work]);

  if (error) return <p className="card">{error}</p>;
  if (text === null) return <p className="card">Writing the note…</p>;
  return (
    <div className="note">
      <div className="row">
        <button
          className="primary"
          disabled={busy}
          onClick={() => void attempt(() => api.download("/api/release-note.docx", work))}
        >
          Download as Word file
        </button>
        <span>Written from the solution files. A disputed value is never stated.</span>
      </div>
      <article className="paper">
        {text.split("\n").filter(Boolean).map((line, i) => {
          const body = pieces(line.replace(/^(#+|-) /, "")).map((p, k) =>
            p.bold ? <strong key={k}>{p.text}</strong> : p.text,
          );
          if (line.startsWith("## ")) return <h3 key={i}>{body}</h3>;
          if (line.startsWith("# ")) return <h2 key={i}>{body}</h2>;
          if (line.startsWith("DRAFT")) return <p key={i} className="draft">{body}</p>;
          return (
            <p key={i} className="line bullet">
              <span className="marker">•</span>
              <span>{body}</span>
            </p>
          );
        })}
      </article>
    </div>
  );
}
