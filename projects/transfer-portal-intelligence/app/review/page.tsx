import Link from "next/link";
import { accuracy, pct, reviewQueue } from "@/lib/review";
import { inches } from "@/lib/queries";
import { isClose } from "@/lib/resolve";
import { view } from "@/lib/view";
import { Act } from "@/components/Act";
import { AskModel } from "@/components/AskModel";
import { StatusBadge, when } from "@/components/format";

export default async function Page() {
  const { vid, day } = await view();
  const [items, acc] = await Promise.all([reviewQueue(vid, day), accuracy(vid, day)]);
  const open = items.filter((i) => !i.verdict);
  const done = items.filter((i) => i.verdict);
  const correct = acc.rule_correct + acc.appr_correct;
  const made = acc.rule_links + acc.appr_links;
  return (
    <>
      <h1>Destinations review</h1>
      <p className="lead">When a school lists a new transfer, the platform has to decide which portal athlete it is. Clear cases are linked by rules. Unclear ones wait here with the evidence; a model can suggest a match, and a person approves it. Some listings fit two brothers, and some belong to nobody in the portal: compare the class and the height, and press <b>None of these</b> when nobody fits. Accuracy is scored against a hidden answer key.</p>
      <div className="stats">
        <div className="stat"><b>{acc.should_link}</b>roster arrivals with a true portal match so far</div>
        <div className="stat"><b>{acc.rule_links}</b>linked by rules ({pct(acc.rule_correct, acc.rule_links)} precise)</div>
        <div className="stat"><b>{open.length}</b>waiting for a person</div>
        <div className="stat"><b>{acc.decided}</b>decided by you</div>
      </div>
      <div className="card">
        <h3>Accuracy against the hidden key (day {day})</h3>
        <div className="scroll"><table><thead><tr><th>Stage</th><th>Links made</th><th>Correct</th><th>Precision</th><th>Recall</th></tr></thead><tbody>
          <tr><td>Rules only</td><td>{acc.rule_links}</td><td>{acc.rule_correct}</td><td>{pct(acc.rule_correct, acc.rule_links)}</td><td>{pct(acc.rule_correct, acc.should_link)}</td></tr>
          <tr><td>Rules plus your approvals</td><td>{made}</td><td>{correct}</td><td>{pct(correct, made)}</td><td>{pct(correct, acc.should_link)}</td></tr>
        </tbody></table></div>
        <p className="muted">Precision: of the links made, how many point at the right athlete. Recall: of the arrivals that do have a portal match, how many are linked. Trap cases (brothers, same name in another sport, same name at another school, newcomers who share a name): {acc.trap_cases} so far, {acc.trap_wrong} wrongly linked. Arrivals with no portal record that correctly stayed unlinked: {acc.unlinked_not_in_portal}.</p>
      </div>
      <h2>Waiting for review ({open.length})</h2>
      {open.length ? open.map((it) => {
        const f = it.fields as Record<string, string | number | null>;
        const names = Object.fromEntries(it.candidates.map((c) => [c.athlete_id, c.card ? `${c.card.first} ${c.card.last}` : c.athlete_id]));
        return (
          <div className="card" key={it.record_id}>
            <div><b>{String(f.first)} {String(f.last)}</b> listed on the <b>{it.dest_name}</b> roster · {when(it.day)} <span className="muted">· record {it.record_id}</span></div>
            <div className="muted">{String(f.sport)} · {String(f.position ?? "no position")} · {String(f.class ?? "no class")} · {f.height ? inches(Number(f.height)) : "no height"} · {f.home_town ? String(f.home_town) : "home town not listed"} · previous school: {f.previous_school ? String(f.previous_school) : "not listed"}</div>
            <div className="cands">
              {it.candidates.map((c) => (
                <div className="cand" key={c.athlete_id}>
                  <div><Link href={`/athletes/${c.athlete_id}`}><b>{names[c.athlete_id]}</b></Link> <span className="badge b-hold">score {c.score}</span></div>
                  {c.card ? <div className="muted">{c.card.position} · {c.card.cls} · {inches(c.card.height)} · {c.card.home_town} · from {c.card.origin_name ?? c.card.juco_school} · <StatusBadge s={c.card.status} /></div> : null}
                  <div className="muted">Agrees on: {c.reasons.filter((r) => !isClose(r)).join(", ") || "nothing"}{c.reasons.some(isClose) ? ` · Close: ${c.reasons.filter(isClose).join(", ")}` : ""}</div>
                  <Act url="/api/review" body={{ action: "approve", record_id: it.record_id, athlete_id: c.athlete_id }} label={`Approve ${names[c.athlete_id]}`} />
                </div>
              ))}
            </div>
            <div className="row" style={{ marginTop: 8 }}>
              <AskModel recordId={it.record_id} names={names} />
              <Act url="/api/review" body={{ action: "reject", record_id: it.record_id }} label="None of these" className="warn" />
            </div>
          </div>
        );
      }) : <div className="card"><p>Nothing waiting. Advance the day: new roster listings arrive daily and the unclear ones land here.</p></div>}
      {done.length ? (
        <>
          <h2>Decided by you ({done.length})</h2>
          <div className="card">
            {done.map((it) => (
              <div className="feedrow" key={it.record_id}>
                <span className="d">{when(it.day)}</span>
                <span>{String((it.fields as Record<string, unknown>).first)} {String((it.fields as Record<string, unknown>).last)} at {it.dest_name}: {it.verdict === "merge" ? `linked to ${it.candidates.find((c) => c.athlete_id === it.decided_athlete)?.card?.first ?? ""} ${it.candidates.find((c) => c.athlete_id === it.decided_athlete)?.card?.last ?? ""}` : "no match"}</span>
                <Act url="/api/review" body={{ action: "undo", record_id: it.record_id }} label="Undo" className="sec" />
              </div>
            ))}
          </div>
        </>
      ) : null}
    </>
  );
}
