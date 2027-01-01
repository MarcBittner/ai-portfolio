import { useCallback, useEffect, useRef, useState } from "react";
import ask from "./api";
import Chart, { type Band } from "./Chart";
import Evidence from "./Evidence";
import Inputs from "./Inputs";
import type { Case, Fix, Look, Outcome, Way } from "./types";
import { about, back, clock, diff, failure, fixText, minutes, n, span, wayText } from "./view";

const BLUE = "#257de0";
const ORANGE = "#d9541b";
const GRAY = "#8a8f98";
type Step = "failure" | "now" | "next";

function Copy({ text, label }: { text: string; label: string }) {
  const [said, setSaid] = useState("");
  return (
    <button
      type="button"
      onClick={() =>
        navigator.clipboard?.writeText(text).then(
          () => setSaid("Copied"),
          () => setSaid("Select the text and copy it"),
        ) ?? setSaid("Select the text and copy it")
      }
    >
      {said || label}
    </button>
  );
}

const Mark = ({ ok, children }: { ok: boolean; children: React.ReactNode }) => (
  <span className={ok ? "mark ok" : "mark bad"}>
    {ok ? "✓" : "✕"} {children}
  </span>
);

export default function App() {
  const [draft, setDraft] = useState<Case | null>(null);
  const [ran, setRan] = useState<Case | null>(null);
  const [look, setLook] = useState<Look | null>(null);
  const [tipping, setTipping] = useState<number | null | undefined>();
  const [ways, setWays] = useState<Way[] | null>(null);
  const [fixes, setFixes] = useState<Fix[] | null>(null);
  const [holds, setHolds] = useState<number | null | undefined>();
  const [step, setStep] = useState<Step>("failure");
  const [way, setWay] = useState<Way["key"]>("wait");
  const [fix, setFix] = useState<Fix["key"] | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [sideError, setSideError] = useState("");
  const [applied, setApplied] = useState<{ name: string; before: Case; lost: number } | null>(null);
  const turn = useRef(0);
  const steps = useRef<HTMLElement>(null);
  const go = (s: Step) => {
    setStep(s);
    steps.current?.scrollIntoView({ block: "start" });
  };

  const replay = useCallback(async (c: Case) => {
    const mine = ++turn.current;
    const current = () => mine === turn.current;
    setBusy(true);
    setError("");
    try {
      const seen = await ask<Look>("rehearse", c);
      if (!current()) return;
      setLook(seen);
      setRan(c);
      setStep("failure");
      setTipping(undefined);
      setWays(null);
      setFixes(null);
      setHolds(undefined);
      setSideError("");
      setBusy(false);
      // The longer answers are fetched while the reader looks at the first one.
      const out = await ask<{ ways: Way[] }>("ways-out", c);
      if (!current()) return;
      setWays(out.ways);
      const ended = out.ways.filter((w) => w.recovered);
      setWay(ended.length ? ended.reduce((a, b) => (b.lost < a.lost ? b : a)).key : "wait");
      const tip = await ask<{ seconds: number | null }>("tipping", c);
      if (!current()) return;
      setTipping(tip.seconds);
      const found = await ask<{ fixes: Fix[] }>("fixes", c);
      if (!current()) return;
      setFixes(found.fixes);
      const best = found.fixes.find((f) => f.recommended);
      setFix((best ?? found.fixes[0]).key);
      const limit = best?.manifests ?? (seen.outcome.recovered ? c.manifests : null);
      if (limit) {
        const h = await ask<{ rate: number | null }>("holds-to", { ...c, manifests: limit });
        if (current()) setHolds(h.rate);
      }
    } catch (e) {
      if (!current()) return;
      setBusy(false);
      const text = (e as Error).message;
      setRan((r) => {
        if (r === c) setSideError(text);
        else setError(text);
        return r;
      });
    }
  }, []);

  const reset = useCallback(async () => {
    setApplied(null);
    setError("");
    try {
      const c = await ask<Case>("sample");
      setDraft(c);
      await replay(c);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [replay]);

  useEffect(() => {
    void reset();
  }, [reset]);

  const changed = !!draft && !!ran && JSON.stringify(draft) !== JSON.stringify(ran);

  return (
    <div className="page">
      <header>
        <div>
          <p className="kicker">Retry storm rehearsal, for site reliability engineers</p>
          <h1>The cause is fixed. Will the service come back?</h1>
          <p className="lead">
            Retries in the client, the edge and the mesh multiply. This tool reads your Istio and Kubernetes manifests, replays a short failure,
            and shows if the service recovers, what ends the outage now, and which lines of YAML prevent the next one. The sample is invented: an
            inference API that asks quota-api before each call.
          </p>
        </div>
        <button type="button" onClick={() => void reset()}>
          Reset sample data
        </button>
      </header>

      {error && (
        <p className="alert" role="alert">
          {error} {look && "Below is still the last replay that worked."}
        </p>
      )}
      {!look && !error && <p className="loading">Replaying the sample failure…</p>}

      <main>
        {look && ran && (
          <div className="results">
            <Verdict look={look} c={ran} tipping={tipping} holds={holds} applied={applied?.name} busy={busy} />
            {applied && !changed && (
              <p className="applied">
                <span>
                  Applied to the manifests: <b>{applied.name}</b>. Before, this failure cost {about(applied.lost)} requests in the time shown. Now it costs{" "}
                  {about(look.outcome.bad)}.
                </span>
                <button
                  type="button"
                  onClick={() => {
                    setDraft(applied.before);
                    setApplied(null);
                    void replay(applied.before);
                  }}
                >
                  Undo
                </button>
              </p>
            )}
            <nav aria-label="Steps" ref={steps}>
              {(
                [
                  ["failure", "1. The failure"],
                  ["now", "2. End it now"],
                  ["next", "3. Prevent the next one"],
                ] as const
              ).map(([key, label]) => (
                <button key={key} type="button" aria-current={step === key ? "step" : undefined} onClick={() => setStep(key)}>
                  {label}
                </button>
              ))}
            </nav>
            {step === "failure" && <Failure look={look} c={ran} go={go} />}
            {step === "now" && <EndIt look={look} c={ran} ways={ways} error={sideError} chosen={way} choose={setWay} go={go} />}
            {step === "next" && (
              <Prevent
                look={look}
                c={ran}
                fixes={fixes}
                error={sideError}
                holds={holds}
                chosen={fix}
                choose={setFix}
                busy={busy}
                apply={(f, name) => {
                  const next = { ...ran, manifests: f.manifests! };
                  setApplied({ name, before: ran, lost: look.outcome.bad });
                  setDraft(next);
                  void replay(next);
                  window.scrollTo({ top: 0, behavior: "smooth" });
                }}
              />
            )}
          </div>
        )}
        {draft && (
          <Inputs
            draft={draft}
            look={look}
            busy={busy}
            changed={changed || !look}
            onChange={setDraft}
            onReplay={() => {
              setApplied(null);
              void replay(draft);
            }}
          />
        )}
      </main>
      <Evidence />
      <Limits notes={look?.notes ?? []} />
    </div>
  );
}

type VerdictProps = { look: Look; c: Case; tipping: number | null | undefined; holds: number | null | undefined; applied?: string; busy: boolean };

function Verdict({ look, c, tipping, holds, busy }: VerdictProps) {
  const o = look.outcome;
  const pool = look.pool.name;
  const what = failure(c, pool);
  const tooSmall = !o.recovered && c.rate >= look.pool.capacity;
  const tries = look.layers.map((l) => l.tries).join(" × ");
  return (
    <section className={`verdict ${o.recovered ? "ok" : "bad"}`} aria-live="polite" aria-busy={busy}>
      <h2>
        {o.recovered
          ? `✓ It comes back${o.recovery_s ? ` ${span(o.recovery_s)} after the failure ends` : " as soon as the failure ends"}.`
          : tooSmall
            ? `✕ ${pool} is too small for this load, with or without a failure.`
            : `✕ ${span(c.trigger.seconds)} of trouble, then it stays down.`}
      </h2>
      <p>
        {o.recovered ? (
          <>
            {what} for {span(c.trigger.seconds)}. {o.bad < 1 ? "No request was lost." : `${about(o.bad)} requests got no good answer.`}{" "}
            {holds ? (
              <>
                It still comes back at <b>{holds >= c.rate * 3 ? `${n(holds)} requests/s or more` : `${n(holds)} requests/s`}</b>; you have {n(c.rate)}.
              </>
            ) : null}
          </>
        ) : tooSmall ? (
          <>
            You have {n(c.rate)} requests/s, and {pool} can do {n(look.pool.capacity)} calls/s. It needs more pods before retries matter.
          </>
        ) : (
          <>
            {what} for {span(c.trigger.seconds)}. It is healthy again at {clock(o.trigger_end)}, but it is busy with calls whose callers have already
            left, and they keep calling again.{" "}
            {tipping ? (
              <b>
                {span(tipping)} of this {tipping === 1 ? "is" : "are"} enough to start it.
              </b>
            ) : null}
          </>
        )}
      </p>
      <dl>
        <div>
          <dt>Calls one request can make</dt>
          <dd>{n(look.calls_per_request)}</dd>
          <p>
            {tries} tries{look.calls_per_request < look.calls_on_paper ? `, cut by timeouts from ${n(look.calls_on_paper)}` : ""}
          </p>
        </div>
        {look.cap ? (
          <div>
            <dt>Most calls in flight to {pool}</dt>
            <dd>{look.cap.pending === null ? "no limit" : n(look.cap.connections + look.cap.pending)}</dd>
            <p>
              {n(look.cap.connections)} connections, {look.cap.pending === null ? "any number" : n(look.cap.pending)} waiting. The rest fail at once.
            </p>
          </div>
        ) : (
          <div>
            <dt>Safe load while everybody retries</dt>
            <dd>
              {n(look.safe_rate, 1)}
              <small>/s</small>
            </dd>
            <p>
              {n(look.pool.capacity)} calls/s ÷ {n(look.calls_per_request)}. You have {n(c.rate)}/s.
            </p>
          </div>
        )}
        {o.recovered ? (
          <div>
            <dt>Error budget this failure uses</dt>
            <dd>
              {n(look.budget_used * 100, 1)}
              <small>%</small>
            </dd>
            <p>of 30 days at {c.slo}%</p>
          </div>
        ) : (
          <div>
            <dt>Error budget gone after</dt>
            <dd>{minutes(look.minutes_to_empty)}</dd>
            <p>30 days at {c.slo}%, all requests failing</p>
          </div>
        )}
      </dl>
    </section>
  );
}

function Charts({ o, look, c, act }: { o: Outcome; look: Look; c: Case; act?: Band }) {
  const s = o.series;
  const from = o.trigger_end - c.trigger.seconds;
  const bands: Band[] = [{ from, to: o.trigger_end, label: failure(c, look.pool.name), tone: "fail" }];
  return (
    <div className="charts">
      <Chart
        title="Requests per second"
        start={s.start}
        bands={act ? [...bands, act] : bands}
        lines={[
          { label: "sent by users", values: s.arrived, color: GRAY, dashed: true },
          { label: `answered within ${n(c.good_within_s, 1)} s`, values: s.good, color: BLUE },
        ]}
      />
      <Chart
        title={`Calls per second that reach ${look.pool.name}`}
        start={s.start}
        bands={act ? [...bands, act] : bands}
        limit={{ value: look.pool.capacity, label: `it can do ${n(look.pool.capacity)}` }}
        lines={[{ label: "calls", values: s.calls, color: ORANGE }]}
        height={170}
      />
    </div>
  );
}

function Failure({ look, c, go }: { look: Look; c: Case; go: (s: Step) => void }) {
  return (
    <section className="panel">
      <Charts o={look.outcome} look={look} c={c} />
      <h3>Who tries how often</h3>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>From, to</th>
              <th className="num">Tries</th>
              <th className="num">Each try</th>
              <th className="num">In all</th>
              <th>Tries again on</th>
              <th>Read from</th>
            </tr>
          </thead>
          <tbody>
            {look.layers.map((l) => (
              <tr key={l.name}>
                <td>{l.name}</td>
                <td className="num">{l.tries}</td>
                <td className="num">{l.per_try ? `${n(l.per_try, 3)} s` : "no limit"}</td>
                <td className="num">{l.timeout ? `${n(l.timeout, 3)} s` : "no limit"}</td>
                <td>{l.retries_on || "nothing"}</td>
                <td>{l.source}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="hint">
        {look.pool.name}: {look.pool.pods} pods × {look.pool.slots_per_pod} at once ÷ {n(c.service_ms)} ms = {n(look.pool.capacity)} calls/s. Up to{" "}
        {n(look.pool.backlog_per_pod)} more wait in each pod.
      </p>
      <button type="button" className="main" onClick={() => go("now")}>
        Compare ways to end it
      </button>
    </section>
  );
}

const Waiting = ({ text, error }: { text: string; error: string }) =>
  error ? (
    <p className="alert" role="alert">
      {error}
    </p>
  ) : (
    <p className="loading">{text}</p>
  );

type EndProps = { look: Look; c: Case; ways: Way[] | null; error: string; chosen: Way["key"]; choose: (k: Way["key"]) => void; go: (s: Step) => void };

function EndIt({ look, c, ways, error, chosen, choose, go }: EndProps) {
  if (!ways)
    return (
      <section className="panel">
        <Waiting error={error} text="Replaying the same incident once for each way to end it. This takes a few seconds…" />
      </section>
    );
  const w = ways.find((x) => x.key === chosen) ?? ways[0];
  const t = wayText(w, look, c);
  const at = look.outcome.trigger_end + c.act_after;
  const healthy = look.outcome.recovered;
  const working = ways.filter((x) => x.recovered);
  const best = !healthy && working.length ? working.reduce((a, b) => (b.lost < a.lost ? b : a)).key : null;
  return (
    <section className="panel">
      <h3>
        It is {clock(at)}, {span(c.act_after)} after the cause was fixed. What do you do?
      </h3>
      {healthy && <p className="hint">With these settings it comes back alone. The table shows what each action would cost.</p>}
      <div className="scroll">
        <table className="pick">
          <thead>
            <tr>
              <th>Action</th>
              <th>Result</th>
              <th className="num">Requests lost, next {span(w.counted_s)}</th>
            </tr>
          </thead>
          <tbody>
            {ways.map((x) => (
              <tr key={x.key} className={x.key === w.key ? "on" : ""} onClick={() => choose(x.key)}>
                <td>
                  <button type="button" className="link" aria-pressed={x.key === w.key} onClick={() => choose(x.key)}>
                    {wayText(x, look, c).name}
                  </button>
                  {x.key === best && <span className="tag">loses least</span>}
                </td>
                <td>
                  <Mark ok={x.recovered}>{back(x, "later")}</Mark>
                </td>
                <td className="num">{about(x.lost)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="chosen">
        <p>
          <b>{t.name}.</b> {t.why}
        </p>
        {w.key === "scale" && <p className="hint">New pods are ready after {n(look.ready_s)} s, by the readinessProbe if there is one.</p>}
        {t.command && (
          <div className="code">
            <pre>{t.command}</pre>
            <Copy text={t.command} label="Copy command" />
          </div>
        )}
        {w.patch && (
          <>
            <p className="hint">
              Apply this, and after {n(w.seconds!)} s apply the original again. While a fault is set, Istio switches off the timeouts and retries of that
              route. The replay counts that in.
            </p>
            <div className="code">
              <pre>{w.patch}</pre>
              <Copy text={w.patch} label="Copy VirtualService" />
            </div>
          </>
        )}
      </div>
      <Charts o={w.outcome} look={look} c={c} act={{ from: at, to: at + (w.key === "shed" ? w.seconds! : 0), label: "you act", tone: "act" }} />
      <button type="button" className="main" onClick={() => go("next")}>
        Find the lasting fix
      </button>
    </section>
  );
}

type PreventProps = {
  look: Look;
  c: Case;
  fixes: Fix[] | null;
  error: string;
  holds: number | null | undefined;
  chosen: Fix["key"] | null;
  choose: (k: Fix["key"]) => void;
  busy: boolean;
  apply: (f: Fix, name: string) => void;
};

function Prevent({ look, c, fixes, error, holds, chosen, choose, busy, apply }: PreventProps) {
  if (!fixes)
    return (
      <section className="panel">
        <Waiting error={error} text="Changing the manifests one way at a time and replaying the same failure. This takes a few seconds…" />
      </section>
    );
  const f = fixes.find((x) => x.key === chosen) ?? fixes[0];
  const t = fixText(f, look, c);
  const best = fixes.find((x) => x.recommended);
  const lines = f.manifests ? diff(c.manifests, f.manifests) : [];
  return (
    <section className="panel">
      <h3>The same failure again, with one thing changed</h3>
      <p className="hint">
        {best
          ? "Recommended is the cheapest change that brings it back, then the one that loses least."
          : look.outcome.recovered
            ? "It comes back with the settings it has, and none of these changes would save a fifth of the lost requests."
            : "None of these changes is enough alone for this failure. Try a shorter failure or more capacity."}
      </p>
      <div className="scroll">
        <table className="pick">
          <thead>
            <tr>
              <th>Change</th>
              <th>Result</th>
              <th className="num">Requests lost</th>
              <th className="num">Cost a month</th>
            </tr>
          </thead>
          <tbody>
            {fixes.map((x) => (
              <tr key={x.key} className={x.key === f.key ? "on" : ""} onClick={() => choose(x.key)}>
                <td>
                  <button type="button" className="link" aria-pressed={x.key === f.key} onClick={() => choose(x.key)}>
                    {fixText(x, look, c).name}
                  </button>
                  {x.recommended && <span className="tag">recommended</span>}
                </td>
                <td>{x.outcome ? <Mark ok={x.recovered}>{back(x, "after it ends")}</Mark> : <Mark ok={false}>Not possible</Mark>}</td>
                <td className="num">{x.outcome ? about(x.lost) : "-"}</td>
                <td className="num">{x.outcome ? `$${n(x.cost)}` : "-"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="chosen">
        <p>
          <b>{t.name}.</b> {t.why}{" "}
          {f.recommended && holds ? `With this change it comes back at up to ${n(holds)} requests/s${holds >= c.rate * 3 ? " or more" : ""}.` : ""}
        </p>
        {lines.length > 0 && (
          <div className="code">
            <pre>
              {lines.map((l, i) => (
                <span key={i} className={l.mark === "+" ? "add" : l.mark === "-" ? "del" : ""}>
                  {l.mark} {l.text}
                  {"\n"}
                </span>
              ))}
            </pre>
          </div>
        )}
        {f.manifests && (
          <button type="button" className="main" disabled={busy} onClick={() => apply(f, t.name)}>
            Apply and replay
          </button>
        )}
      </div>
      {f.outcome && <Charts o={f.outcome} look={look} c={c} />}
    </section>
  );
}

function Limits({ notes }: { notes: string[] }) {
  return (
    <section className="panel limits">
      <h2>What the replay assumes</h2>
      <ul>
        {notes.map((x) => (
          <li key={x}>
            <b>Your manifests:</b> {x}
          </li>
        ))}
        <li>The pods of the last service finish a call even when the caller has left, as threaded gunicorn workers do. Servers that cancel recover more easily.</li>
        <li>All its pods share one queue, each call takes the average time, and requests arrive evenly. Uneven load tips over sooner.</li>
        <li>The services in between pass errors on and stop when their caller has left. Their own limits are not replayed.</li>
        <li>Liveness probes, outlier detection and the autoscaler's own timing are not replayed.</li>
        <li>The client tries again on any error, also on a 503 from a shed.</li>
      </ul>
    </section>
  );
}
