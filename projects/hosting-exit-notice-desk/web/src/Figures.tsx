import { useEffect, useRef, useState } from "react";
import * as api from "./api";
import type { Plan, Site, Skill, Work } from "./types";

interface Props {
  active: boolean; plan: Plan; busy: boolean; onUse: (label: string, plan: Plan) => Promise<boolean>;
  attempt: (label: string, job: () => Promise<void>) => Promise<boolean>;
}
const SKILLS: [Skill, string][] = [["devops", "DevOps"], ["cloud", "Cloud"], ["systems", "Systems"]];
const NONE = { devops: 0, cloud: 0, systems: 0 };

/** Stays mounted while hidden, so that figures typed but not used yet survive a look at another screen. */
export function Figures({ active, plan, busy, onUse, attempt }: Props) {
  const [draft, setDraft] = useState(plan);
  const [clients, setClients] = useState("");
  const [finished, setFinished] = useState("");
  const [listed, setListed] = useState(false);
  const written = useRef<Plan>();
  useEffect(() => { setDraft(plan); setListed(false); }, [plan]);
  useEffect(() => {
    if (!active || written.current === plan) return;
    written.current = plan;
    void attempt("Writing out the lists", async () => {
      const lists = await api.exportLists(plan);
      setClients(lists.environments_csv);
      setFinished(lists.finished_csv);
      setListed(true);
    }).then((ok) => { if (!ok) written.current = undefined; });
  }, [active, plan, attempt]);

  const { hosting, aws, contractors, team } = draft;
  const host = (part: Partial<Plan["hosting"]>) => setDraft({ ...draft, hosting: { ...hosting, ...part } });
  const cloud = (part: Partial<Plan["aws"]>) => setDraft({ ...draft, aws: { ...aws, ...part } });
  const hire = (part: Partial<Plan["contractors"]>) => setDraft({ ...draft, contractors: { ...contractors, ...part } });
  const work = (i: number, part: Partial<Work>) => setDraft({ ...draft, work: draft.work.map((w, j) => (i === j ? { ...w, ...part } : w)) });
  const people = (i: number, site: Site, skill: Skill, n: number) => work(i, { [site]: { ...draft.work[i][site], [skill]: n } });

  const use = async () => {
    let next = draft;
    const read = await attempt("Reading your figures", async () => { next = await api.importLists(draft, clients, finished); });
    if (read) await onUse("New figures are in use", next);
  };
  const file = (set: (text: string) => void) => async (e: React.ChangeEvent<HTMLInputElement>) => {
    const chosen = e.target.files?.[0];
    if (chosen) set(await chosen.text());
    e.target.value = "";
  };

  return (
    <>
      <p className="hint">Type over the sample, then press <strong>Use these figures</strong>. The answer above stays as it is until you do.</p>
      <form id="figures-form" onSubmit={(e) => { e.preventDefault(); void use(); }}>
        <section>
          <div className="head"><h2>Contracts, team and other work</h2><button className="primary" disabled={busy || !listed}>Use these figures</button></div>
          <div className="columns">
            <fieldset>
              <legend>Old hosting contract</legend>
              <Day label="Plan date" value={draft.as_of} set={(as_of) => setDraft({ ...draft, as_of })} />
              <Day label="Notice must arrive by" value={hosting.notice_due} set={(notice_due) => host({ notice_due })} />
              <Day label="Term ends" value={hosting.term_end} set={(term_end) => host({ term_end })} />
              <Num label="Monthly fee, $" value={hosting.monthly_fee} set={(monthly_fee) => host({ monthly_fee })} />
              <Num label="Renews by itself for, months" value={hosting.renewal_months} set={(renewal_months) => host({ renewal_months })} />
              <Num label="Price rise on renewal, %" value={hosting.renewal_uplift_pct} set={(renewal_uplift_pct) => host({ renewal_uplift_pct })} />
              <Num label="Extension on offer, months" value={hosting.extension_months} set={(extension_months) => host({ extension_months })} />
              <Num label="Extension premium, %" value={hosting.extension_premium_pct} set={(extension_premium_pct) => host({ extension_premium_pct })} />
              <Num label="Holdover rate, % of the fee" value={hosting.holdover_pct} set={(holdover_pct) => host({ holdover_pct })} />
              <Num label="Longest holdover allowed, months" value={hosting.holdover_max_months} set={(holdover_max_months) => host({ holdover_max_months })} />
            </fieldset>
            <fieldset>
              <legend>AWS commitment</legend>
              {aws.years.map((y, i) => {
                const year = (part: Partial<typeof y>) => cloud({ years: aws.years.map((v, j) => (i === j ? { ...v, ...part } : v)) });
                return (
                  <div key={i}>
                    <Day label={`Year ${i + 1} ends`} value={y.end} set={(end) => year({ end })} />
                    <Num label={`Year ${i + 1} commitment, $`} value={y.commitment} set={(commitment) => year({ commitment })} />
                  </div>
                );
              })}
              <Num label="Spent in year 1 so far, $" value={aws.spent_to_date} set={(spent_to_date) => cloud({ spent_to_date })} />
              <Num label="AWS bill today, $ a month" value={aws.baseline_monthly} set={(baseline_monthly) => cloud({ baseline_monthly })} />
              <Num label="AWS cost while building, % of live" value={aws.build_share_pct} set={(build_share_pct) => cloud({ build_share_pct })} />
            </fieldset>
            <fieldset>
              <legend>Limits and contractors</legend>
              <Num label="Clients may go dark in, of 100 runs" value={draft.dark_tolerance_pct} set={(dark_tolerance_pct) => setDraft({ ...draft, dark_tolerance_pct })} />
              <Num label="Cutovers in one weekend" value={draft.cutovers_per_weekend} set={(cutovers_per_weekend) => setDraft({ ...draft, cutovers_per_weekend })} />
              <Num label="Contractor arrives after, weeks" value={contractors.lead_weeks} set={(lead_weeks) => hire({ lead_weeks })} />
              <Num label="US contractor, $ a week" value={contractors.us_weekly} set={(us_weekly) => hire({ us_weekly })} />
              <Num label="India contractor, $ a week" value={contractors.india_weekly} set={(india_weekly) => hire({ india_weekly })} />
            </fieldset>
          </div>
          <h3>Team</h3>
          <div className="scroll">
            <table className="inputs">
              <thead><tr><th>Skill</th><th>US people</th><th>of them on run duty</th><th>India people</th><th>of them on run duty</th></tr></thead>
              <tbody>
                {SKILLS.map(([key, label]) => (
                  <tr key={key}>
                    <th scope="row">{label}</th>
                    {(["us", "run_us", "india", "run_india"] as const).map((f) => (
                      <td key={f}><Num hidden label={`${label} ${f.replace("_", " ")}`} value={team[key][f]}
                        set={(n) => setDraft({ ...draft, team: { ...team, [key]: { ...team[key], [f]: n } } })} /></td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <h3>Other work that holds people</h3>
          <div className="scroll">
            <table className="inputs">
              <thead>
                <tr><th>Work</th><th>Ends</th>{["US", "India"].flatMap((s) => SKILLS.map(([, l]) => <th key={s + l}>{s} {l}</th>))}<th>Cost of a week’s pause, $</th><th>May pause</th><th /></tr>
              </thead>
              <tbody>
                {draft.work.map((w, i) => (
                  <tr key={i}>
                    <td><input aria-label="Work name" value={w.name} title={w.why} onChange={(e) => work(i, { name: e.target.value })} /></td>
                    <td><input aria-label={`${w.name} ends`} type="date" required value={w.end} onChange={(e) => work(i, { end: e.target.value })} /></td>
                    {(["us", "india"] as const).flatMap((s) => SKILLS.map(([k, l]) => (
                      <td key={s + k}><Num hidden label={`${w.name} ${s} ${l}`} value={w[s][k]} set={(n) => people(i, s, k, n)} /></td>
                    )))}
                    <td className="cost"><Num hidden label={`${w.name} cost of a week's pause`} value={w.cost_per_week} set={(cost_per_week) => work(i, { cost_per_week })} /></td>
                    <td><input aria-label={`${w.name} may pause`} type="checkbox" checked={w.can_pause}
                      onChange={(e) => work(i, { can_pause: e.target.checked, paused: w.paused && e.target.checked })} /></td>
                    <td><button type="button" onClick={() => setDraft({ ...draft, work: draft.work.filter((_, j) => j !== i) })}>Remove</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <button type="button" disabled={draft.work.length >= 10} onClick={() => setDraft({
            ...draft, work: [...draft.work, { name: `Work ${draft.work.length + 1}`, end: hosting.term_end, us: NONE, india: NONE, cost_per_week: 0, can_pause: true, paused: false, why: "" }],
          })}>Add work</button>
        </section>
      </form>

      <section>
        <div className="head"><h2>Clients and finished moves</h2><button className="primary" form="figures-form" disabled={busy || !listed}>Use these figures</button></div>
        <p className="hint">
          Edit the lists, paste from a sheet with the same columns, or choose a CSV file. Clients move in the order of the list.{" "}
          <code>weeks</code> is the work left before the cutover, and <code>bake_weeks</code> is how long the old copy is kept after it.
          Freezes look like 2027-06-12/2027-09-06, with ; between two. The chances come from planned against actual weeks of the finished moves.
        </p>
        <div className="columns two">
          <div>
            <label htmlFor="clients">Clients to move</label>
            <textarea id="clients" rows={11} spellCheck={false} value={clients} onChange={(e) => setClients(e.target.value)} />
            <input type="file" aria-label="Clients to move, CSV file" accept=".csv,.tsv,.txt" onChange={file(setClients)} />
          </div>
          <div>
            <label htmlFor="finished">Finished moves</label>
            <textarea id="finished" rows={11} spellCheck={false} value={finished} onChange={(e) => setFinished(e.target.value)} />
            <input type="file" aria-label="Finished moves, CSV file" accept=".csv,.tsv,.txt" onChange={file(setFinished)} />
          </div>
        </div>
      </section>
    </>
  );
}

function Num({ label, value, set, hidden }: { label: string; value: number; set: (n: number) => void; hidden?: boolean }) {
  // Kept as text while typing: a cleared field must stay empty, not jump to 0.
  const [text, setText] = useState(String(value));
  useEffect(() => { if (Number(text) !== value) setText(String(value)); }, [value]); // eslint-disable-line
  const input = (
    <input type="number" min="0" step="any" required aria-label={hidden ? label : undefined} value={text}
      onChange={(e) => { setText(e.target.value); if (e.target.value !== "") set(Number(e.target.value)); }} />
  );
  return hidden ? input : <label className="field"><span>{label}</span>{input}</label>;
}

function Day({ label, value, set }: { label: string; value: string; set: (iso: string) => void }) {
  return <label className="field"><span>{label}</span><input type="date" required value={value} onChange={(e) => set(e.target.value)} /></label>;
}
