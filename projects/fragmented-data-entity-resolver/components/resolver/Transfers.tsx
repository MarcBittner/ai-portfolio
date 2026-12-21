import type { Kind, RunView, StatusView, TransferView } from "@/lib/engine/types";
import { call, useLoad } from "./api";
import { Loading, Reset, Stat } from "./ui";

const STATE: Record<string, readonly [string, string]> = {
  landed: ["ok", "landed"], review: ["warnc", "needs review"], open: ["muted", "still in the portal"], conflict: ["bad", "conflict"],
};

export function Transfers({ kind }: { kind: Kind }) {
  const { data, error, reload } = useLoad(async () => {
    const [status, run, t] = await Promise.all([call<StatusView>(kind, "/api/status"), call<RunView>(kind, "/api/run"), call<TransferView[]>(kind, "/api/transfers")]);
    return { status, run, t };
  }, [kind]);
  if (!data) return <Loading error={error} />;
  const { status, run, t } = data;
  const n = (s: string) => t.filter((x) => x.state === s).length;
  return (
    <>
      <div className="stats">
        <Stat n={t.length} label="portal entries" />
        <Stat n={n("landed")} label="destination found" cls="ok" />
        <Stat n={n("review")} label="need a person" cls="warnc" />
        <Stat n={n("open")} label="no roster match yet" />
        {n("conflict") ? <Stat n={n("conflict")} label="two destinations" cls="bad" /> : null}
        <Stat n={run.records} label={`records in ${Object.keys(run.sources).length} sources`} />
      </div>
      <div className="card">
        <p style={{ marginTop: 0 }}><b>Try this:</b> open <b>2 · Review queue</b>, press <b>Ask AI</b> on a pair, approve or reject it, then come back here. The destination updates. <b>4 · Accuracy</b> shows precision and recall per source pair.</p>
        <p className="muted">Proposer: {status.proposer}. Every AI answer is labelled with the one that produced it. <Reset kind={kind} done={reload} /></p>
      </div>
      <div className="card scroll">
        <table>
          <thead><tr><th>athlete</th><th>sport</th><th>entered</th><th>from</th><th>destination</th><th>status</th><th>why</th></tr></thead>
          <tbody>
            {t.map((x) => (
              <tr key={x.id}>
                <td><b>{x.name}</b><br /><span className="muted">{x.position} · {x.class}</span></td>
                <td>{x.sport}</td>
                <td className="nw">{x.entered}</td>
                <td>{x.from}{x.juco.length ? <><br /><span className="muted">earlier: {x.juco.join(", ")}</span></> : null}</td>
                <td>{x.to.length ? <b>{x.to.join(" / ")}</b> : "–"}</td>
                <td className={`nw ${STATE[x.state][0]}`}>{STATE[x.state][1]}</td>
                <td className="muted">{x.how.join("; ") || "–"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
