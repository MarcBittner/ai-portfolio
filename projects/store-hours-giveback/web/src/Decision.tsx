import { useState } from "react";
import { financeNote, hours, sums, usd, whyStop } from "./engine/brief";
import { rosterCsv } from "./engine/csv";
import { money, type Ask, type Plan, type StorePlan } from "./engine/plan";
import type { Standards } from "./engine/types";
import { download, NumberField, slug } from "./parts";
import { ASK_LIMITS, fingerprint, type Release, type WeekKind } from "./state";
import type { RepairNote } from "./worker";

const plural = (n: number, one: string, many = one + "s") => `${n} ${n === 1 ? one : many}`;

export function repairText(r: RepairNote): string {
  if (!r.fits) return "no single change makes the week better any more. Open the store";
  const parts = [];
  if (r.readers) parts.push(`${plural(r.readers, "more RFID reader")}`);
  if (r.hours >= 0.5) parts.push(`${hours(r.hours)} more labor`);
  if (r.hours <= -0.5) parts.push(`${hours(-r.hours)} less labor`);
  return parts.length ? parts.join(" and ") : "the same hours at other times";
}

interface Props {
  plan: Plan; ask: Ask; std: Standards; week: WeekKind; repairs: RepairNote[]; released: Record<string, Release>; busy: boolean;
  setAsk: (a: Partial<Ask>) => void; setWeek: (w: WeekKind) => void; open: (store: string, day?: number) => void; release: (rows: StorePlan[]) => void;
}

export function Decision({ plan, ask, std, week, repairs, released, busy, setAsk, setWeek, open, release }: Props) {
  const s = sums(plan);
  const [copied, setCopied] = useState("");
  const broken = plan.stores.filter((r) => r.verdict === "fix");
  const ready = plan.stores.filter((r) => r.verdict !== "fix");
  const missing = Math.max(0, ask.hours - plan.planHours);
  const next = plan.stores.filter((r) => r.next).sort((a, b) => a.next!.perHour - b.next!.perHour)[0];
  const note = financeNote(plan, ask, repairs.map((r) => ({ store: r.store, what: repairText(r) })));
  const out = plan.stores.filter((r) => released[r.store.name]);

  return (
    <>
      <section className="ask" aria-label="The ask">
        <NumberField label="Finance wants out of store labor" unit="hours" value={ask.hours} min={ASK_LIMITS.hours[0]} max={ASK_LIMITS.hours[1]} onSet={(n) => setAsk({ hours: n })} />
        <div className="field">
          <label htmlFor="week">Trade in that week</label>
          <select id="week" value={week} onChange={(e) => setWeek(e.target.value as WeekKind)}>
            <option value="normal">Normal week</option>
            <option value="peak">Peak week</option>
          </select>
        </div>
        <NumberField label="Week starts in" unit="days" value={ask.daysAhead} min={ASK_LIMITS.daysAhead[0]} max={ASK_LIMITS.daysAhead[1]} onSet={(n) => setAsk({ daysAhead: n })} />
        <NumberField label="Accept a loss up to" unit="$ per hour cut" value={ask.acceptPerHour} min={ASK_LIMITS.acceptPerHour[0]} max={ASK_LIMITS.acceptPerHour[1]} onSet={(n) => setAsk({ acceptPerHour: n })} />
        <NumberField label="Most from one store" unit="% of its hours" value={ask.maxSharePct} min={ASK_LIMITS.maxSharePct[0]} max={ASK_LIMITS.maxSharePct[1]} onSet={(n) => setAsk({ maxSharePct: n })} />
      </section>

      <section className={busy ? "answer busy" : "answer"} aria-live="polite">
        <h1>{plan.planHours > 0 ? missing > 0 ? <>Give back <b>{plan.planHours}</b> of the {ask.hours} hours.</> : <>Give back <b>all {ask.hours} hours</b>.</> : ask.hours === 0 ? "No hours asked for." : "Give back nothing yet."}</h1>
        {broken.length > 0 && (
          <p>
            {broken.length === plan.stores.length ? "No store" : plural(broken.length, "store")} {broken.length === plan.stores.length ? "can" : "cannot"} give an
            hour until {broken.length === 1 ? "its" : "the"} daily routine fits the roster:{" "}
            {broken.map((r, i) => <span key={r.store.name}>{i > 0 && ", "}<button className="link" onClick={() => open(r.store.name, r.base.brokenDays[0])}>{r.store.name}</button></span>)}.
          </p>
        )}
        {missing > 0 && next && <p>The next hour is at {next.store.name} and costs {usd(next.next!.perHour)}. It saves {usd(next.store.wage)} in wages. {next.next!.breaks.length ? `What breaks: ${next.next!.breaks.join("; ")}` : whyStop(next, ask)}.</p>}
      </section>

      <section>
        <h2>The same ask, cut two ways</h2>
        <p className="lead">
          A flat cut takes an equal share from every store, an hour a day off the{" "}
          <select aria-label="Where a flat cut is taken" value={ask.flatFrom} onChange={(e) => setAsk({ flatFrom: e.target.value as Ask["flatFrom"] })}>
            <option value="opening">earliest shift</option>
            <option value="closing">latest shift</option>
          </select>
          . This plan takes an hour only where the routine still fits without it.
        </p>
        <div className="scroll">
          <table className="compare">
            <thead><tr><th /><th>Flat cut</th><th>This plan</th></tr></thead>
            <tbody>
              <tr><th>Labor out</th><td>{hours(s.flat.hours)}</td><td>{hours(s.plan.hours)}</td></tr>
              <tr><th>Wages saved</th><td>{usd(s.flat.wages)}</td><td>{usd(s.plan.wages)}</td></tr>
              <tr><th>Change pay owed</th><td>{usd(s.flat.changePay)}</td><td>{usd(s.plan.changePay)}</td></tr>
              <tr><th>RFID counts that stop fitting</th><td className={s.flat.counts > 0 ? "red" : ""}>{s.flat.counts}</td><td>{s.plan.counts}</td></tr>
              <tr><th>More orders short shipped</th><td className={s.flat.shorts > 0.5 ? "red" : ""}>{Math.round(s.flat.shorts)}</td><td>{Math.round(s.plan.shorts)}</td></tr>
              <tr><th>Units not refilled to the floor</th><td className={s.flat.refills > 0.5 ? "red" : ""}>{Math.round(s.flat.refills).toLocaleString("en-US")}</td><td>{Math.round(s.plan.refills).toLocaleString("en-US")}</td></tr>
              <tr><th>Selling, opening or closing left uncovered</th><td className={s.flat.uncovered > 0 ? "red" : ""}>{hours(s.flat.uncovered)}</td><td>{hours(s.plan.uncovered)}</td></tr>
              <tr><th>Lost to work left undone</th><td className={s.flat.loss > 0.5 ? "red" : ""}>{usd(s.flat.loss)}</td><td>{usd(s.plan.loss)}</td></tr>
              <tr className="total"><th>Net for the week</th><td className={s.flat.net < 0 ? "red" : ""}>{usd(s.flat.net)}</td><td>{usd(s.plan.net)}</td></tr>
            </tbody>
          </table>
        </div>
        {s.flat.uncovered > 0 && <p className="note">Uncovered selling hours have no price here, so the flat cut looks better than it is. A week with an uncovered floor should not go out.</p>}
      </section>

      <section>
        <div className="head-row">
          <h2>Store by store</h2>
          <button disabled={busy || !ready.length} onClick={() => release(ready)}>Release {plural(ready.length, "store")} that {ready.length === 1 ? "fits" : "fit"}</button>
        </div>
        <div className="scroll">
          <table className="stores">
            <thead><tr><th>Store</th><th className="num">Hours now</th><th className="num">Gives</th><th>Why it stops there</th><th className="num">Flat cut nets</th><th>Next step</th></tr></thead>
            <tbody>
              {plan.stores.map((r) => {
                const fix = repairs.find((x) => x.store === r.store.name);
                const rel = released[r.store.name];
                const same = rel && rel.print === fingerprint(r, std);
                return (
                  <tr key={r.store.name}>
                    <td><button className="link" onClick={() => open(r.store.name, r.base.brokenDays[0])}>{r.store.name}</button><small>{r.store.format}</small></td>
                    <td className="num">{hours(r.base.paidHours)}</td>
                    <td className="num"><b className={r.verdict === "fix" ? "red" : r.verdict === "gives" ? "green" : ""}>{hours(r.plan.hours)}</b></td>
                    <td className="why">{whyStop(r, ask)}{r.verdict === "fix" && <small>To make it fit: {fix ? repairText(fix) : "working it out"}</small>}</td>
                    <td className={`num ${money(r, r.flat).net < 0 ? "red" : ""}`}>{usd(money(r, r.flat).net)}</td>
                    <td>
                      {r.verdict === "fix"
                        ? <button onClick={() => open(r.store.name, r.base.brokenDays[0])}>{rel ? "Fix, then release again" : "Fix first"}</button>
                        : <button disabled={busy || same} onClick={() => release([r])}>{same ? "Released" : rel ? "Release again" : "Release"}</button>}
                      {rel && !same && <small className="amber">Changed since release</small>}
                      {rel && <button className="link small" onClick={() => download(`${slug(r.store.name)}-brief.txt`, rel.brief)}>{same ? "Store brief" : "Last released brief"}</button>}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        {out.length > 0 && <button className="second" onClick={() => download("released-rosters.csv", rosterCsv(out.map((r) => ({ name: r.store.name, shifts: released[r.store.name].shifts }))), "text/csv")}>Download released rosters (CSV)</button>}
      </section>

      <section>
        <h2>Answer to finance</h2>
        <pre className="memo">{note}</pre>
        <div className="buttons">
          <button onClick={() => navigator.clipboard?.writeText(note).then(() => setCopied("Copied."), () => setCopied("The browser refused. Use Download."))
            ?? setCopied("This browser cannot copy. Use Download.")}>Copy</button>
          <button className="second" onClick={() => download("answer-to-finance.txt", note)}>Download</button>
          <span role="status">{copied}</span>
        </div>
      </section>
    </>
  );
}
