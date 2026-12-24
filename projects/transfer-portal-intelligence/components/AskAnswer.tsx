"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import type { Answer } from "@/lib/ask";

type Reply = Answer & { error?: string; partial?: string };

async function readAnswer(body: string, onLine: (d: Reply) => void) {
  const r = await fetch("/api/ask", { method: "POST", headers: { "content-type": "application/json" }, body });
  if (!r.ok || !r.body) throw new Error("no answer");
  const reader = r.body.pipeThrough(new TextDecoderStream()).getReader();
  let buf = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) return;
    const lines = (buf + value).split("\n");
    buf = lines.pop()!;
    for (const l of lines) onLine(JSON.parse(l));
  }
}

export function AskAnswer({ question, filters }: { question: string; filters: string }) {
  const [a, setA] = useState<Reply | null>(null);
  useEffect(() => {
    let live = true;
    setA(null);
    let last: Reply | null = null;
    const show = (d: Reply) => { last = d; if (live) setA(d); };
    const failed = () => { if (!last || last.partial !== undefined) show({ error: "No written answer right now. The filters and results below still apply." } as Reply); };
    readAnswer(JSON.stringify({ question, filters }), show).then(failed, failed);
    return () => { live = false; };
  }, [question, filters]);
  if (!a) return <div className="muted" role="status" style={{ marginTop: 8 }}>Reading the matching athletes…</div>;
  if (a.partial !== undefined) return <div style={{ marginTop: 8 }}><p style={{ margin: "0 0 6px", fontWeight: 600 }}>{a.partial}</p><div className="muted" role="status">Choosing the best fits…</div></div>;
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
