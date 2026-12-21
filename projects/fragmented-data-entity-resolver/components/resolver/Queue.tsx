import { useEffect, useState } from "react";
import type { Kind, PairView } from "@/lib/engine/types";
import { call, useLoad } from "./api";
import { Loading } from "./ui";

const featPill = (v: number | null) => (v === null ? "–" : v === 0 || v === 1 ? (v ? "✓" : "✗") : v);
const verdictClass = (v: string) => (v === "merge" ? "ok" : v === "no_merge" ? "bad" : "warnc");

function Side({ kind, id, src, m }: { kind: Kind; id: string; src: string; m: Record<string, string> }) {
  return (
    <div>
      <b>{id}</b> <span className="muted">{src}</span><br />{m.name}<br />
      {kind === "sports"
        ? Object.entries(m).filter(([k]) => k !== "name").map(([k, v]) => <span key={k}><span className="muted">{k}</span> {String(v)}<br /></span>)
        : <>{m.email} · {m.phone}<br />{m.dob} · {m.address}</>}
    </div>
  );
}

function PairCard({ kind, x, onChange }: { kind: Kind; x: PairView; onChange: (x: PairView) => void }) {
  const [busy, setBusy] = useState<"" | "ask" | "decide">("");
  const [err, setErr] = useState("");
  const act = async (what: "ask" | "decide", path: string, body: Record<string, string>) => {
    setBusy(what);
    setErr("");
    try { onChange(await call<PairView>(kind, path, body)); } catch (e) { setErr(e instanceof Error ? e.message : "failed"); }
    setBusy("");
  };
  const pair = { a: x.a, b: x.b };
  return (
    <div className="card" data-testid={`pair-${x.a}-${x.b}`}>
      <div className="two">
        <Side kind={kind} id={x.a} src={x.src[0]} m={x.mask.a} />
        <Side kind={kind} id={x.b} src={x.src[1]} m={x.mask.b} />
      </div>
      <p className="chips">
        {Object.entries(x.feats).map(([k, v]) => <span className="pill" key={k}>{k} {featPill(v)}</span>)}
        <span className="muted">score {x.score}</span>
      </p>
      <p>
        Proposal: <b className={verdictClass(x.proposal.verdict)}>{x.proposal.verdict}</b> — {x.proposal.reason}
        {x.proposal.fields.length ? <><br /><span className="muted">Cites: {x.proposal.fields.join(", ")}</span></> : null}
        <br /><span className="warnc" data-testid="answered-by">{x.proposal_live ? `Answered by: ${x.proposal.label}` : `Not asked yet · showing the rule-based triage · ${x.proposal.label}`}</span>
      </p>
      <div className="row">
        {x.decision
          ? <b>Decided: {x.decision}</b>
          : <>
              <button type="button" className="sec" disabled={!!busy} onClick={() => act("ask", "/api/propose", pair)}>{busy === "ask" ? "asking…" : x.proposal_live ? "Ask again" : "Ask AI"}</button>
              <button type="button" disabled={!!busy} onClick={() => act("decide", "/api/decide", { ...pair, verdict: "merge" })}>Approve merge</button>
              <button type="button" className="sec" disabled={!!busy} onClick={() => act("decide", "/api/decide", { ...pair, verdict: "no_merge" })}>Reject</button>
            </>}
        {err ? <span className="err">{err}</span> : null}
      </div>
    </div>
  );
}

export function Queue({ kind }: { kind: Kind }) {
  const { data, error } = useLoad(() => call<PairView[]>(kind, "/api/queue"), [kind]);
  const [items, setItems] = useState<PairView[] | null>(null);
  const [all, setAll] = useState("");
  useEffect(() => setItems(data), [data]);
  if (!items) return <Loading error={error} />;
  const open = items.filter((x) => !x.decision);
  const put = (n: PairView) => setItems((cur) => (cur ?? []).map((x) => (x.a === n.a && x.b === n.b ? n : x)));
  return (
    <>
      <p className="muted">
        {open.length} open of {items.length}. The proposer suggests; only you decide.{" "}
        <button type="button" className="sec" disabled={!!all || !open.length} onClick={async () => {
          let n = 0;
          for (const x of open) {
            setAll(`asking ${++n}/${open.length}…`);
            try { put(await call<PairView>(kind, "/api/propose", { a: x.a, b: x.b })); } catch { break; }
          }
          setAll("");
        }}>{all || "Ask AI for all open"}</button>
      </p>
      {items.map((x) => <PairCard key={`${x.a}-${x.b}`} kind={kind} x={x} onChange={put} />)}
    </>
  );
}
