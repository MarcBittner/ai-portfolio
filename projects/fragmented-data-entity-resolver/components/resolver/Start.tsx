import type { Kind, RunView, StatusView } from "@/lib/engine/types";
import { call, useLoad } from "./api";
import { Loading, Reset, Stat } from "./ui";

export function Start({ kind }: { kind: Kind }) {
  const { data, error, reload } = useLoad(async () => ({ status: await call<StatusView>(kind, "/api/status"), r: await call<RunView>(kind, "/api/run") }), [kind]);
  if (!data) return <Loading error={error} />;
  const { status, r } = data;
  return (
    <>
      <div className="stats">
        <Stat n={r.records} label={`records in ${Object.keys(r.sources).length} sources`} />
        <Stat n={r.all_pairs.toLocaleString("en-US")} label="possible pairs" />
        <Stat n={r.candidates} label="after blocking on tokens" />
        <Stat n={r.merged_by_rule} label="merged by rule" cls="ok" />
        <Stat n={r.review} label="grey zone → review" cls="warnc" />
        <Stat n={r.entities} label="entities now" />
      </div>
      <div className="card">
        <p style={{ marginTop: 0 }}><b>Try this (about 3 minutes)</b></p>
        <ol>
          <li>Open <b>2 · Entities</b>: each person is one entity, every field names the record it came from, every link names its rule.</li>
          <li>Open <b>3 · Review queue</b>, press <b>Ask AI</b> on a pair, then approve or reject. Look at <b>Audit log</b>.</li>
          <li>Open <b>4 · Eval</b>: precision and recall per source pair against the answer key, and the regression gate.</li>
        </ol>
        <p className="muted">Proposer: {status.proposer}. Every AI answer is labelled with the one that produced it.</p>
        <Reset kind={kind} done={reload} />
      </div>
    </>
  );
}
