import { hours, money, num } from "./logic";
import type { Desk, Settings } from "./types";
import { Badge, NumberField, type PageProps } from "./ui";

export function Swap({ desk, review, busy, commit, run }: PageProps) {
  const s = desk.settings;
  const edit = (key: keyof Settings, v: number) => (now: Desk) => {
    const moved = now.settings.limit_moved || ((key === "limit" || key === "sureness") && now.questions.some((q) => q.cases.some((c) => c.answer !== null)));
    return { ...now, settings: { ...now.settings, [key]: v, limit_moved: moved } };
  };
  const set = (key: keyof Settings, label: string) => (v: number) => commit(edit(key, v), `${label} set to ${num(v)}`);
  const many = desk.questions.length > 1;
  const first = review.questions.find((q) => q.verdict === null && q.next);
  const sample = desk.questions.some((q) => q.cases.some((c) => c.sample_answer));
  const moved = review.questions.filter((q) => q.verdict === "switch").length;

  return (
    <>
      <h1>Can the cheaper model replace the one that reads our charts?</h1>
      <p className="lead">For whoever owns a clinical AI model. The current model and the candidate {many ? `answered the same ${desk.questions.length} questions` : "answered the same question"} on {num(review.charts)} charts.
        They disagree on <b>{num(review.disagreements)} of {num(review.answers)} answers</b>. Only those can show which model is safer, so a clinician reads only those, and stops when the rest cannot change the verdict.{sample && " This sample is invented."}</p>
      {first ? <p><a className="button primary" href={`#/q/${first.id}`}>{first.read ? "Read the next chart" : "Read the first chart"}: {desk.questions.find((q) => q.id === first.id)!.name}</a></p> : <p><a className="button primary" href="#/note">Open the release note</a></p>}

      <div className="columns">
        <div className="scroll card flush"><table className="questions">
          <thead><tr><th>Question to the model</th><th>Verdict and reason</th><th className="r">Read</th></tr></thead>
          <tbody>{desk.questions.map((q) => {
            const l = review.questions.find((x) => x.id === q.id)!;
            return (
              <tr key={q.id}>
                <td><b>{q.name}</b><small>Harmful miss: “{q.harmful}” where “{q.harmful === "yes" ? "no" : "yes"}” is right</small></td>
                <td><Badge look={l} /><p>{l.why}</p>{l.verdict === "switch" && <p>Staff time for needless answers: {hours(l.extra_hours)} a month.</p>}
                  {l.disagreements > 0 && (l.verdict === null && l.next ? <a className="button" href={`#/q/${q.id}`}>Read charts</a> : <a className="button" href={`#/q/${q.id}`}>See the charts</a>)}</td>
                <td className="r" data-l="Read">{l.read} of {l.disagreements}</td>
              </tr>
            );
          })}</tbody>
        </table></div>

        <aside className="card">
          <h2>What the swap brings</h2>
          <p className="big">{money(review.saves)} <small>saved a month</small></p>
          <p className="muted">{moved} of {desk.questions.length} questions move. {moved > 0 && `Their answers take ${s.candidate_seconds} s, not ${s.current_seconds} s. `}{moved < desk.questions.length && `The rest stay on the current model. If all moved, it would be ${money(review.could_save)}.`}</p>
          <h2>Your limits</h2>
          <NumberField label="More harmful misses you accept in 1,000 charts" value={s.limit} onSave={set("limit", "Limit")} />
          <label><span>How sure you want to be</span>
            <select value={s.sureness} disabled={busy} onChange={(e) => void run(edit("sureness", Number(e.target.value)), `Sureness set to ${e.target.value}%`)}>
              <option value={90}>90%</option><option value={95}>95%</option><option value={99}>99%</option>
            </select></label>
          {s.limit_moved && <p className="note"><b>Changed after charts had been read.</b> A limit chosen after seeing answers proves less. The release note says so.</p>}
          <details><summary>Prices and volume</summary>
            <NumberField label="Answers a month, each question" value={s.volume} onSave={set("volume", "Answers a month")} />
            <NumberField label="Current model, $ for 1,000 answers" value={s.current_price} onSave={set("current_price", "Current price")} />
            <NumberField label="Candidate, $ for 1,000 answers" value={s.candidate_price} onSave={set("candidate_price", "Candidate price")} />
            <NumberField label="Current model, seconds for an answer" value={s.current_seconds} onSave={set("current_seconds", "Current seconds")} />
            <NumberField label="Candidate, seconds for an answer" value={s.candidate_seconds} onSave={set("candidate_seconds", "Candidate seconds")} />
            <NumberField label="Staff minutes lost to a needless answer" value={s.minutes} onSave={set("minutes", "Minutes")} />
          </details>
        </aside>
      </div>
      <p className="muted">Mistakes both models make on the same chart are not seen here. This compares the two. It does not say how good either is.</p>
    </>
  );
}
