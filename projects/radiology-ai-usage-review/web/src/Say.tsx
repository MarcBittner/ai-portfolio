import type { Account } from "./App";
import type { Analysis } from "./core/analyse";
import type { Sooner } from "./core/claims";
import { longDate } from "./core/dates";
import type { Plan } from "./core/plan";
import { FEW, hours, pct } from "./view";

type Verdict = "Say it" | "Say it with the limit" | "Do not say it";

export function Say({ account, a, plan, sooner }: { account: Account; a: Analysis; plan: Plan; sooner: Sooner }) {
  const s = account.settings, target = pct(s.target), review = longDate(s.reviewDay);
  const reaches = plan.verdict === "already" || plan.verdict === "reaches";
  const enough = sooner.groups.filter((g) => g.enough);
  const claims: { claim: string; verdict: Verdict; why: string; table?: boolean }[] = [
    { claim: `Readers used the AI on ${pct(a.usedShare)} of eligible chest X-rays`, verdict: a.eligible >= FEW ? "Say it" : "Do not say it",
      why: a.eligible < FEW ? `Only ${a.eligible} eligible studies in this log. Too few to quote.` : `${a.used} of ${a.eligible}, opened before the report was signed. Opened does not mean agreed with.` },
    { claim: `The AI processes ${pct(a.supplierShare)} of studies`, verdict: "Say it with the limit",
      why: `True only of the ${a.received} studies it received. ${a.lost.not_sent} eligible studies never arrived and are missing from that figure.` },
    { claim: "Studies flagged urgent are reported sooner", verdict: sooner.holds ? "Say it" : "Do not say it", table: true,
      why: !enough.length ? "No referral source has 20 flagged and 20 unflagged studies to compare."
        : sooner.holds ? `Within the same referral source they are ${pct(sooner.saving)} sooner, and shuffled flags almost never show that. The raw figure, ${pct(sooner.rawSaving)}, is inflated: do not use it.`
          : `The raw figure is ${sooner.rawSaving >= 0 ? `${pct(sooner.rawSaving)} sooner` : "later, not sooner"}. Within the same referral source the difference is ${pct(Math.max(0, sooner.saving))}. ${sooner.saving < 0.1 ? "Emergency patients are flagged more and reported first anyway." : "It is not steady enough across sources to rely on."}` },
    { claim: `Use will be at ${target} by the review on ${review}`, verdict: plan.verdict === "past" ? "Do not say it" : reaches ? "Say it with the limit" : "Do not say it",
      why: plan.verdict === "past" ? "That date has passed." : `The estimate is ${pct(plan.projected)}. ${reaches ? (plan.chosen.length ? "It depends on each fix landing on its date, so name the dates and the owners." : "It assumes nothing else breaks.") : "Say what is in the way and which date would work."}` },
    { claim: "The AI finds things readers miss", verdict: "Do not say it",
      why: "This log has no final diagnosis. It takes a clinical audit of the cases where report and AI differ, led by the trust." },
  ];
  return (
    <>
      <h2>What the log lets you say to the trust</h2>
      <p className="lead">Five sentences that end up in review packs, tested on this log.</p>
      <ul className="claims">
        {claims.map((c) => (
          <li key={c.claim} className={c.verdict === "Do not say it" ? "no" : c.verdict === "Say it" ? "yes" : "limit"}>
            <b className="stamp">{c.verdict}</b>
            <div>
              <h3>{c.claim}</h3>
              <p>{c.why}</p>
              {c.table && (
                <div className="scroll"><table>
                  <thead><tr><th>Middle time to report</th><th>Flagged urgent</th><th>Not flagged</th><th>Compared</th></tr></thead>
                  <tbody>
                    <tr><td>All together</td><td>{hours(sooner.rawFlagged)}</td><td>{hours(sooner.rawUnflagged)}</td><td>No, mixes patients</td></tr>
                    {sooner.groups.map((g) => (
                      <tr key={g.source}><td>{g.source} only</td><td>{hours(g.flaggedHours)} ({g.flagged})</td><td>{hours(g.unflaggedHours)} ({g.unflagged})</td><td>{g.enough ? "Yes" : "No, under 20"}</td></tr>
                    ))}
                  </tbody>
                </table></div>
              )}
            </div>
          </li>
        ))}
      </ul>
    </>
  );
}
