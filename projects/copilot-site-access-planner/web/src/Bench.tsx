import { useMemo } from "react";
import type { SiteView } from "./App";
import { describe } from "./engine/actions";
import { CONTROLS, evaluate, people, type Context, type Control, type Evaluation } from "./engine/plan";
import { linkText } from "./engine/reach";
import type { Tenant } from "./engine/tenant";
import { CONTROL, count, list, sameSet, why } from "./words";

type Props = { tenant: Tenant; ctx: Context; view: SiteView; setPlan: (c: Control[]) => void; answer: (key: string, v: "keep" | "cut") => void };

const HEAD = ["Wrong people Copilot answers", "Wrong people it answers from the next file saved", "Team or users locked out", "Wrong people who can still open a file", "Lose Copilot on their files", "In effect"];
const n = (f: Evaluation["cutOff"]) => people(f).length;

export function Bench({ tenant, ctx, view, setPlan, answer }: Props) {
  const site = tenant.sites.find((s) => s.name === view.name)!;
  const { today, final, stopgap } = view.advice, e = view.chosen;
  const singles = useMemo(
    () => Object.fromEntries(CONTROLS.map((c) => [c, evaluate(tenant, view.name, [c], ctx)])) as Record<Control, Evaluation>, [tenant, ctx, view.name]);
  const routes: { name: string; term?: string; e: Evaluation }[] = [
    { name: "Leave as it is", e: today },
    ...(["hide", "label", "root", "restrict"] as Control[]).filter((c) => singles[c].actions.length).map((c) => ({ name: CONTROL[c].name, term: CONTROL[c].term, e: singles[c] })),
    ...(stopgap ? [{ name: "Advice: stopgap for now", e: stopgap }] : []),
    { name: stopgap ? "Advice: the real fix after that" : "Advice", e: final },
  ];
  const toggle = (c: Control) => setPlan(e.controls.includes(c) ? e.controls.filter((x) => x !== c) : CONTROLS.filter((x) => x === c || e.controls.includes(x)));
  const waysIn = [...new Map(e.copilotLeaks.map((l) => [`${l.path}|${l.how}`, l])).values()];
  const reasons = why(final, singles);

  return (
    <section className="bench">
      <h2>{site.name}</h2>
      <p className="muted">For {site.team}. {site.items.toLocaleString("en-US")} items. {site.ownerActive ? "The owner can sign off." : "No active owner, so sign-off takes longer."}{site.kind === "onedrive" ? " A OneDrive cannot be hidden from Copilot." : ""}</p>

      <h3>What each route does here</h3>
      <div className="scroll">
        <table className="routes cards">
          <thead><tr><th>Route</th>{HEAD.map((h) => <th key={h}>{h}</th>)}<th></th></tr></thead>
          <tbody>
            {routes.map((r, i) => {
              const mine = sameSet(r.e.controls, e.controls);
              const cell = (label: string, v: number, bad = "bad") => <td data-label={label} className={`num ${v ? bad : "ok"}`}>{v}</td>;
              return (
                <tr key={i} className={`${mine ? "on" : ""} ${r.name.startsWith("Advice") ? "advice" : ""}`}>
                  <td>{r.name}{r.term && <span className="hint">{r.term}</span>}{r.name.startsWith("Advice") && <span className="hint">{r.e.controls.map((c) => CONTROL[c].name).join(" + ") || "No change needed"}</span>}</td>
                  {cell(HEAD[0], n(r.e.copilotLeaks))}{cell(HEAD[1], n(r.e.tomorrow))}{cell(HEAD[2], n(r.e.cutOff))}{cell(HEAD[3], n(r.e.openLeaks), "warn")}{cell(HEAD[4], n(r.e.lostCopilot), "warn")}
                  <td data-label={HEAD[5]} className="num">{r.e.controls.length ? `Day ${r.e.lead}` : "Today"}</td>
                  <td>{mine ? <span className="hint">Chosen</span> : <button onClick={() => setPlan(r.e.controls)}>Choose</button>}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <div className="why"><h3>Why this advice</h3><ul>{reasons.map((x) => <li key={x}>{x}</li>)}</ul></div>

      <div className="two">
        <div>
          <h3>Controls on this site</h3>
          {CONTROLS.map((c) => {
            const off = c === "hide" && site.kind === "onedrive";
            return (
              <label key={c} className={`control ${off ? "off" : ""}`}>
                <input type="checkbox" checked={e.controls.includes(c)} disabled={off} onChange={() => toggle(c)} />
                <span><b>{CONTROL[c].name}</b>{off ? " Not available for a OneDrive." : ` ${CONTROL[c].effect}`}
                  {!off && !singles[c].actions.length && <i> Changes nothing here.</i>}</span>
              </label>
            );
          })}
        </div>
        <div>
          <h3>What that leaves</h3>
          {waysIn.length ? <>
            <p><b>Copilot answers {count(n(e.copilotLeaks), "person", "people")} who should not see these files:</b> {list(people(e.copilotLeaks))}.</p>
            <ul className="ways">{waysIn.slice(0, 6).map((l) => <li key={l.path + l.how}><code>{l.path}</code> through {l.how}</li>)}</ul>
            {waysIn.length > 6 && <p className="muted">And {waysIn.length - 6} more ways in.</p>}
          </> : <p className="okline">Copilot answers nobody in {ctx.wave} from a file not meant for them.</p>}
          {!waysIn.length && e.tomorrow.length > 0 && <p><b>The next sensitive file saved here would reach {count(n(e.tomorrow), "person", "people")}.</b></p>}
          {e.cutOff.length > 0 && <p className="badline"><b>Locked out of work they do:</b> {list(people(e.cutOff))}.</p>}
          {e.lostCopilot.length > 0 && <p><b>Keep access but lose Copilot here:</b> {list(people(e.lostCopilot))}.</p>}
          {e.openLeaks.length > 0 && <p><b>Can still open a sensitive file by hand:</b> {list(people(e.openLeaks))}.</p>}
          {e.liveLinks.map((l) => <p key={l.linkId}><b>{l.principal} on {l.scope}</b> {linkText(l)}.</p>)}
          {e.questions.length > 0 && <>
            <h3>Ask the site owner</h3>
            {e.questions.map((x) => (
              <div key={x.key} className="ask">
                <p>{x.person} is not on the team but used {list(x.files, 2)} in the last {ctx.lookback} days. Keeping them means they may read {x.scope === "/" ? "everything that follows the site's own permissions" : `all of ${x.scope}`}. {ctx.answers[x.key] ? "" : "Until the owner answers, the plan treats this as access to remove."}</p>
                <div className="row">
                  <button aria-pressed={ctx.answers[x.key] === "keep"} onClick={() => answer(x.key, "keep")}>Keep {x.person}</button>
                  <button aria-pressed={ctx.answers[x.key] === "cut"} onClick={() => answer(x.key, "cut")}>Remove {x.person}</button>
                </div>
              </div>
            ))}
          </>}
          {e.actions.length > 0 && <><h3>Steps, in this order</h3><ol>{e.actions.map((a, i) => <li key={i}>{describe(a)}</li>)}</ol></>}
        </div>
      </div>
    </section>
  );
}
