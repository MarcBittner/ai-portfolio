"use client";
import { useCallback, useEffect, useState, type ReactElement } from "react";

type Kind = "sports" | "customer";
type Json = Record<string, any>;

const TABS: Record<Kind, [string, string][]> = {
  sports: [["transfers", "1 · Transfers"], ["queue", "2 · Review queue"], ["entity", "3 · Athletes"], ["eval", "4 · Accuracy"], ["audit", "Audit log"], ["src", "Source records"]],
  customer: [["start", "1 · Link"], ["entity", "2 · Entities"], ["queue", "3 · Review queue"], ["eval", "4 · Eval"], ["audit", "Audit log"], ["src", "Sources vs linker view"]],
};

const INTRO: Record<Kind, [string, string]> = {
  sports: ["Transfer portal athlete resolver", "Portal entries, new-school rosters and JUCO records list the same athletes with nicknames, typos, abbreviated schools, position changes and missing fields, and with no shared ID. Rules link the clear cases, an AI suggests on the unclear ones, a person approves, and every link is scored against a hidden answer key. Athletes and schools are made up."],
  customer: ["Fragmented-data entity resolver", "Three systems hold the same people under different spellings. Sources tokenise their own data, so the linker only sees hashes and Bloom filters. Rules decide the clear cases, an AI triages the grey zone, a person approves or rejects, and every decision is audited and scored against a hidden answer key. Synthetic data only."],
};

const STATE: Record<string, [string, string]> = {
  landed: ["ok", "landed"], review: ["warnc", "needs review"], open: ["muted", "still in the portal"], conflict: ["bad", "conflict"],
};

async function call(kind: Kind, path: string, body?: unknown): Promise<Json> {
  const r = await fetch(`${path}?d=${kind}`, body === undefined ? undefined : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.detail ?? `${path} ${r.status}`);
  return d;
}

function useLoad<T>(load: () => Promise<T>, deps: unknown[]): { data: T | null; error: string; reload: () => void } {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const [n, setN] = useState(0);
  useEffect(() => {
    let live = true;
    setData(null);
    setError("");
    load().then((d) => live && setData(d)).catch((e) => live && setError(e instanceof Error ? e.message : "failed"));
    return () => { live = false; };
  }, [...deps, n]);
  return { data, error, reload: () => setN((x) => x + 1) };
}

function Loading({ error }: { error: string }) {
  return error ? <div className="card"><span className="err">{error}</span></div> : <p className="muted" role="status">loading…</p>;
}

function Stat({ n, label, cls }: { n: number | string; label: string; cls?: string }) {
  return <div className="stat"><b className={cls}>{n}</b>{label}</div>;
}

function Reset({ kind, done }: { kind: Kind; done: () => void }) {
  const [busy, setBusy] = useState(false);
  return (
    <button type="button" className="sec" disabled={busy} onClick={async () => { setBusy(true); try { await call(kind, "/api/reset", {}); done(); } finally { setBusy(false); } }}>
      Reset reviewer decisions
    </button>
  );
}

function Transfers({ kind }: { kind: Kind }) {
  const { data, error, reload } = useLoad(async () => {
    const [status, run, t] = await Promise.all([call(kind, "/api/status"), call(kind, "/api/run"), call(kind, "/api/transfers")]);
    return { status, run, t: t as unknown as Json[] };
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

function Start({ kind }: { kind: Kind }) {
  const { data, error, reload } = useLoad(async () => ({ status: await call(kind, "/api/status"), r: await call(kind, "/api/run") }), [kind]);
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

function Entities({ kind }: { kind: Kind }) {
  const { data, error } = useLoad(async () => ((await call(kind, "/api/entities")) as unknown as Json[]).filter((e) => e.size > 1).sort((a, b) => b.size - a.size), [kind]);
  if (!data) return <Loading error={error} />;
  return (
    <>
      <p className="muted">
        {data.length} {kind === "sports" ? "athletes found in more than one source. Every field names the listing it came from." : "multi-record entities. Values are masked: the review view never shows full personal data."}
      </p>
      {data.map((e) => (
        <div className="card" key={e.id}>
          <div className="row"><b>{e.id}</b><span className="pill">{e.size} records · {e.sources.join(" + ")}</span></div>
          <table>
            <thead><tr><th>field</th><th>value</th><th>taken from</th></tr></thead>
            <tbody>
              {Object.entries(e.golden as Json).map(([k, v]) => (
                <tr key={k}><td>{k}</td><td>{v.value}</td><td><code>{v.from}</code> <span className="muted">{v.source}</span></td></tr>
              ))}
            </tbody>
          </table>
          <p className="muted" style={{ marginBottom: 0 }}>
            links: {e.links.map((l: Json, i: number) => <span key={i}>{i ? " · " : ""}<code>{l.pair.join("↔")}</code> {l.rule}</span>)}
          </p>
        </div>
      ))}
    </>
  );
}

const featPill = (v: number | null) => (v === null ? "–" : v === 0 || v === 1 ? (v ? "✓" : "✗") : v);
const verdictClass = (v: string) => (v === "merge" ? "ok" : v === "no_merge" ? "bad" : "warnc");

function Side({ kind, id, src, m }: { kind: Kind; id: string; src: string; m: Json }) {
  return (
    <div>
      <b>{id}</b> <span className="muted">{src}</span><br />{m.name}<br />
      {kind === "sports"
        ? Object.entries(m).filter(([k]) => k !== "name").map(([k, v]) => <span key={k}><span className="muted">{k}</span> {String(v)}<br /></span>)
        : <>{m.email} · {m.phone}<br />{m.dob} · {m.address}</>}
    </div>
  );
}

function PairCard({ kind, x, onChange }: { kind: Kind; x: Json; onChange: (x: Json) => void }) {
  const [busy, setBusy] = useState<"" | "ask" | "decide">("");
  const [err, setErr] = useState("");
  const act = async (what: "ask" | "decide", path: string, body: Json) => {
    setBusy(what);
    setErr("");
    try { onChange(await call(kind, path, body)); } catch (e) { setErr(e instanceof Error ? e.message : "failed"); }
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
        {Object.entries(x.feats as Record<string, number | null>).map(([k, v]) => <span className="pill" key={k}>{k} {featPill(v)}</span>)}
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

function Queue({ kind }: { kind: Kind }) {
  const { data, error } = useLoad(async () => (await call(kind, "/api/queue")) as unknown as Json[], [kind]);
  const [items, setItems] = useState<Json[] | null>(null);
  const [all, setAll] = useState("");
  useEffect(() => setItems(data), [data]);
  if (!items) return <Loading error={error} />;
  const open = items.filter((x) => !x.decision);
  const put = (n: Json) => setItems((cur) => (cur ?? []).map((x) => (x.a === n.a && x.b === n.b ? n : x)));
  return (
    <>
      <p className="muted">
        {open.length} open of {items.length}. The proposer suggests; only you decide.{" "}
        <button type="button" className="sec" disabled={!!all || !open.length} onClick={async () => {
          let n = 0;
          for (const x of open) {
            setAll(`asking ${++n}/${open.length}…`);
            try { put(await call(kind, "/api/propose", { a: x.a, b: x.b })); } catch { break; }
          }
          setAll("");
        }}>{all || "Ask AI for all open"}</button>
      </p>
      {items.map((x) => <PairCard key={`${x.a}-${x.b}`} kind={kind} x={x} onChange={put} />)}
    </>
  );
}

const prf = (o: Json) => <><td>{o.precision.toFixed(3)}</td><td>{o.recall.toFixed(3)}</td><td>{o.f1.toFixed(3)}</td><td>{o.tp}/{o.fp}/{o.fn}</td></>;

function Eval({ kind }: { kind: Kind }) {
  const { data: r, error } = useLoad(() => call(kind, "/api/eval"), [kind]);
  if (!r) return <Loading error={error} />;
  const g = r.grey_zone, l = r.live_proposals;
  return (
    <>
      <div className="card">
        <b>Regression gate:</b> <span className={r.gate_failures.length ? "bad" : "ok"}>{r.gate_failures.length ? `FAIL ${r.gate_failures.join("; ")}` : "pass"}</span>
        <span className="muted"> · floors in gate.{kind}.json · same numbers on every run (offline, fixed data)</span>
      </div>
      {Object.entries(r.modes as Json).map(([m, row]) => (
        <div className="card" key={m}>
          <b>{m}</b>
          <table>
            <thead><tr><th>pairs</th><th>precision</th><th>recall</th><th>F1</th><th>tp/fp/fn</th></tr></thead>
            <tbody>
              <tr><td><b>overall</b></td>{prf(row.overall)}</tr>
              {Object.entries(row.classes as Json).map(([k, c]) => <tr key={k}><td>{k}</td>{prf(c)}</tr>)}
            </tbody>
          </table>
        </div>
      ))}
      <div className="card">
        <b>Grey zone triage (rule-based proposer)</b>
        <p>{g.pairs} pairs · {g.proposer_committed} committed, {g.proposer_correct} correct · {g.left_for_human} left to a person</p>
        <b>Live AI proposals this session</b>
        <p>{l.asked ? `${l.asked} asked · ${l.committed} committed, ${l.correct} correct vs key · ${l.unsure} unsure · answered by: ${l.tiers.join(", ")}` : "none yet — use Ask AI in the review queue"}</p>
      </div>
    </>
  );
}

function Audit({ kind }: { kind: Kind }) {
  const { data, error } = useLoad(async () => (await call(kind, "/api/audit")) as unknown as Json[], [kind]);
  if (!data) return <Loading error={error} />;
  if (!data.length) return <p className="muted">No decisions yet.</p>;
  return (
    <div className="card scroll">
      <table>
        <thead><tr><th>time (UTC)</th><th>pair</th><th>decision</th><th>proposal</th><th>overrode</th></tr></thead>
        <tbody>
          {data.map((x, i) => (
            <tr key={i}>
              <td>{x.t}</td><td><code>{x.pair.join(" ↔ ")}</code></td><td>{x.verdict}</td>
              <td>{x.proposal} <span className="muted">{x.proposal_label}</span></td><td>{x.overrode_proposal ? "yes" : "no"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Sources({ kind }: { kind: Kind }) {
  const { data: r, error } = useLoad(async () => (await call(kind, "/api/records")) as unknown as Json[], [kind]);
  if (!r) return <Loading error={error} />;
  if (kind === "sports") {
    return (
      <>
        <p className="muted">All {r.length} listings as each source holds them. Blank cells are missing in that source.</p>
        <div className="card scroll">
          <table>
            <thead><tr><th>id</th><th>name</th><th>sport</th><th>pos</th><th>class</th><th>home town</th><th>height</th><th>listed at</th><th>previous school</th></tr></thead>
            <tbody>
              {r.map(({ raw: x }) => (
                <tr key={x.id}><td><code>{x.id}</code></td><td>{x.first} {x.last}</td><td>{x.sport}</td><td>{x.position}</td><td>{x.cls}</td><td>{x.home_town}</td><td>{x.height}</td><td>{x.school}</td><td>{x.previous_school}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </>
    );
  }
  return (
    <>
      <p className="muted">Left: what each source holds (synthetic). Right: all the linker receives. First 40 records.</p>
      <div className="card scroll">
        <table>
          <thead><tr><th>id</th><th>name</th><th>email</th><th>phone</th><th>dob</th><th>linker: email / phone / dob tokens</th></tr></thead>
          <tbody>
            {r.slice(0, 40).map((x) => (
              <tr key={x.raw.id}>
                <td><code>{x.raw.id}</code></td><td>{x.raw.first} {x.raw.last}</td><td>{x.raw.email}</td><td>{x.raw.phone}</td><td>{x.raw.dob}</td>
                <td><code>{x.linker.email || "–"} / {x.linker.phone || "–"} / {x.linker.dob[0] || "–"}</code></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

const VIEWS: Record<string, (p: { kind: Kind }) => ReactElement> = {
  transfers: Transfers, start: Start, entity: Entities, queue: Queue, eval: Eval, audit: Audit, src: Sources,
};

export function Resolver({ kind }: { kind: Kind }) {
  const [tab, setTab] = useState(TABS[kind][0][0]);
  const pick = useCallback((k: string) => setTab(k), []);
  const [title, intro] = INTRO[kind];
  const View = VIEWS[tab];
  return (
    <>
      <h1>{title}</h1>
      <p className="lead">{intro}</p>
      <div className="tabs" role="tablist">
        {TABS[kind].map(([k, label]) => (
          <button key={k} type="button" role="tab" aria-selected={k === tab} className={k === tab ? "on" : ""} onClick={() => pick(k)}>{label}</button>
        ))}
      </div>
      <View kind={kind} />
    </>
  );
}
