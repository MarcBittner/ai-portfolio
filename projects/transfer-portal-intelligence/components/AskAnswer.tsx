"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import type { Answer } from "@/lib/ask";

export function AskAnswer({ question, filters }: { question: string; filters: string }) {
  const [a, setA] = useState<(Answer & { error?: string }) | null>(null);
  useEffect(() => {
    let live = true;
    setA(null);
    fetch("/api/ask", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ question, filters }) })
      .then((r) => r.json())
      .catch(() => ({ error: "No written answer right now. The filters and results below still apply." }))
      .then((d) => { if (live) setA(d); });
    return () => { live = false; };
  }, [question, filters]);
  if (!a) return <div className="muted" role="status" style={{ marginTop: 8 }}>Reading the matching athletes…</div>;
  if (a.error) return <div className="muted" style={{ marginTop: 8 }}>{a.error}</div>;
  return (
    <div className="askanswer" style={{ marginTop: 8 }}>
      <p style={{ margin: "0 0 6px", fontWeight: 600 }}>{a.answer}</p>
      {a.picks.length ? <ol style={{ margin: "0 0 6px", paddingLeft: 20, listStyle: "decimal" }}>{a.picks.map((p) => <li key={p.id} style={{ marginBottom: 4 }}><Link href={`/athletes/${p.id}`}><b>{p.name}</b></Link>: {p.why}</li>)}</ol> : null}
      {a.caveat ? <div className="muted">{a.caveat}</div> : null}
      <div className="muted">{a.by} read {a.read < a.total ? `${a.read} of ${a.total}` : a.read} matching athletes. Names and numbers in the list are checked against the database.</div>
    </div>
  );
}
