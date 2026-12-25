import type { Do } from "./App";
import type { Ask, Covers, Entry, Run, State } from "./api";
import { Cell } from "./Runs";
import { GLYPH, cap, day, groups, phase, showCard, value } from "./view";

const SOURCE: Record<string, string> = { "slack.message": "Slack message", "linear.issue": "Linear issue", "github.comment": "GitHub comment", cron: "Schedule", http: "HTTP call" };

function Card({ title, covers, other, tone }: { title: string; covers: Covers; other?: Covers; tone?: string }) {
  return (
    <div className={`card ${tone ?? ""}`}>
      <h3>{title}</h3>
      <dl>
        <dt>asked of</dt>
        <dd className={other && other.to !== covers.to ? "differs" : ""}>{covers.to}</dd>
        {showCard(covers).map(([k, v]) => (
          <div key={k}>
            <dt>{k}</dt>
            <dd className={other && String(other.show[k]) !== v ? "differs" : ""}>{v}</dd>
          </div>
        ))}
      </dl>
      <p>
        A yes lets through: {covers.releases.length ? covers.releases.map((r) => r.tool).join(", ") : "nothing outside"}.
      </p>
    </div>
  );
}

const result = (e: Entry) =>
  e.state === "skipped" ? "skipped" : e.kind === "approval" ? `yes from ${e.by}` : e.kind === "wait" ? "date reached"
  : e.kind === "effect" ? "sent" : Object.entries(e.output).map(([k, v]) => `${k} ${k === "returns_until" ? day(String(v)) : v}`).join(", ");

export function Detail({ state, run, busy, doIt }: { state: State; run: Run; busy: boolean; doIt: Do }) {
  const now = phase(state);
  const plan = now === "live" ? null : state.plan!.runs.find((p) => p.run === run.id) ?? null;
  const half = plan?.state === "started";
  const pending = plan && (half || plan.state === "checked" || plan.state === "stayed" || plan.state === "changed");
  const row = groups(state).flatMap((g) => g.rows).find((r) => r.run.id === run.id);
  const marks = pending ? plan.marks : row && !plan ? row.marks : [];
  const open = run.asks.find((a) => a.state === "open");
  const replaced = run.asks.filter((a) => a.state === "replaced").at(-1);
  const both = !!open && replaced?.replaced_by === open.id;
  const given = run.asks.filter((a) => a.state === "yes" || a.state === "open").at(-1);
  const reply = (a: Ask, answer: "yes" | "no") => doIt(`asks/${a.id}`, { answer }, () => (answer === "yes" ? `${cap(a.covers.to)} said yes to run ${run.id}.` : `${cap(a.covers.to)} said no. Run ${run.id} ends here.`));
  const tokens = run.journal.reduce((n, e) => n + e.tokens, 0);

  return (
    <section className="detail" id="detail" aria-label={`Run ${run.id}`}>
      <h2>Run {run.id}</h2>
      <p className="quote">
        {SOURCE[run.source] ?? run.source}
        {typeof run.event.text === "string" && <>: “{run.event.text}”</>}
      </p>
      {run.note && <p className="stop">{run.note}</p>}

      {pending && plan.verdict !== "moves" && (
        <p className={`why ${plan.verdict}`}>
          {plan.reason}
          {plan.verdict === "stays" && plan.changes.map((c) => ` It went out with ${c.what} ${value(c.what, c.from)}, version ${state.plan!.version} says ${value(c.what, c.to)}.`)}
        </p>
      )}
      {pending && plan.verdict === "ask" && plan.asks && given && (
        <div className="cards">
          <Card title={given.state === "yes" ? `${cap(given.covers.to)} said yes to` : `${cap(given.covers.to)} is looking at`} covers={given.covers} other={plan.asks} />
          <Card title={`Version ${state.plan!.version} would ask`} covers={plan.asks} other={given.covers} tone="ask" />
        </div>
      )}
      {!pending && both && (
        <div className="cards">
          <Card title={`Question ${replaced!.id}, replaced`} covers={replaced!.covers} other={open!.covers} />
          <Card title={`Question ${open!.id}, open`} covers={open!.covers} other={replaced!.covers} tone="ask" />
        </div>
      )}
      {!(pending && plan.verdict === "ask") && !both && open && <Card title={`Question ${open.id}, open`} covers={open.covers} />}

      {half && <p className="stop">{plan.effects.map((e) => e.tool).join(", ")} may be out already, and is not in the journal yet. This run takes no answer until a worker has finished its move.</p>}
      <div className="actions">
        {open && !half && (
          <>
            <button className="main" disabled={busy} onClick={() => reply(open, "yes")}>
              Say yes to {showCard(open.covers).at(-1)!.join(" ")}
            </button>
            <button disabled={busy} onClick={() => reply(open, "no")}>Say no</button>
          </>
        )}
        {replaced && (
          <button disabled={busy} onClick={() => reply(replaced, "yes")}>
            Press yes in the old message ({showCard(replaced.covers).at(-1)!.join(" ")})
          </button>
        )}
        {run.status === "waiting" && run.until && !half && (
          <button disabled={busy} onClick={() => doIt("clock", { to: run.until }, (s) => `It is ${day(s.clock)}. Every run that slept until then went on.`)}>
            Move the sample clock to {day(run.until)}
          </button>
        )}
      </div>

      <ol className="journal">
        {(marks.length ? marks : (state.versions.find((v) => v.version === run.version)?.steps ?? []).map((s) => ({ step: s.id, fate: run.journal.some((e) => e.step === s.id) ? ("kept" as const) : s.id === run.waiting ? ("asleep" as const) : ("ahead" as const) }))).map((m) => {
          const e = run.journal.find((x) => x.step === m.step);
          return (
            <li key={m.step}>
              <Cell fate={m.fate} />
              <b>{m.step}</b>
              <span>
                {m.fate !== "kept" && GLYPH[m.fate][1]}
                {e && (m.fate === "kept" || m.fate === "again" || m.fate === "clash") && `${m.fate === "kept" ? "" : ", was "}${result(e)}`}
                {e?.kind === "model" && <i> {e.by === "model" ? `model, ${e.tokens} tokens` : "plain rules, no model"}</i>}
              </span>
            </li>
          );
        })}
      </ol>
      <p className="small">
        On version {run.version}. Model use so far: {tokens ? `${tokens} tokens` : "none, plain rules read the message"}.
        {plan && ` The move asks the model ${plan.modelCalls === 0 ? "nothing again" : `${plan.modelCalls} time${plan.modelCalls > 1 ? "s" : ""} again`}.`}
      </p>
    </section>
  );
}
