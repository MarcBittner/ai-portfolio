export type Result = {
  answer: string;
  source: string;
  citations: { id: string; title: string; text: string; score: number }[];
  account: { unit: string; lineage: string[] } | null;
  draft: { id: string; status: string } | null;
  warnings: string[];
  trace: { step: string; detail: string; ms: number }[];
};

export function Answer({ result }: { result: Result }) {
  return (
    <section className="card">
      {result.warnings.map((w) => (
        <p key={w} className="warn">Stale data: {w}</p>
      ))}
      <p className="answer">{result.answer}</p>
      <p className="muted">Answered by: {result.source}</p>
      {result.draft && <p className="pill">Draft {result.draft.id}: {result.draft.status}</p>}
      {result.citations.map((c) => (
        <details key={c.id}>
          <summary>{c.id} · {c.title}</summary>
          <p>{c.text}</p>
        </details>
      ))}
      {result.account && (
        <p className="muted">Lineage, source rows: {result.account.lineage.join(", ")}</p>
      )}
      <details>
        <summary>Trace</summary>
        <ol>
          {result.trace.map((t) => (
            <li key={t.step + t.ms}>{t.step}: {t.detail} ({t.ms} ms)</li>
          ))}
        </ol>
      </details>
    </section>
  );
}
