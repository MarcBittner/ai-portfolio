import { num } from "./model";
import { useData, Wait } from "./parts";

type Data = {
  cut_audit: { read: number; states_the_conclusion: number; reviewer_framing: { id: string; why: string }[]; read_by: string };
  leak_probe: { scored_on: number; scored_year: number; auc: Record<string, number>; words_toward_deny: string[]; words_toward_approve: string[] } | null;
  agreement: { checked: number; agreed: number; checked_by: string; disagreements: { id: string; question: string; labeller: string; checker: string; why: string }[] } | null;
  labelling: { route: string; date: string; criteria: { model: string; calls: number; criteria_kept: number; dropped_quote_not_found: number }; labels: { model: string; calls: number; cases: number } } | null;
};

const VIEWS: [string, string][] = [
  ["whole_text", "Whole review"],
  ["dropped_sentences", "Only the sentences removed"],
  ["kept_facts", "Only the facts kept"],
  ["request_only", "Only the line saying what was asked for"],
];

export default function Checks() {
  const { data, error } = useData<Data>("/api/checks");
  if (!data) return <Wait error={error} />;
  const { leak_probe: leak, agreement: ag, labelling: lab, cut_audit: cut } = data;
  return (
    <>
      <section className="hero">
        <h1>How we tried to avoid fooling ourselves</h1>
        <p className="lead">The reviews were written by people who knew the outcome. That is the main risk, so it is measured.</p>
      </section>
      {leak && (
        <section className="panel">
          <h2>Can the verdict be guessed from what is left?</h2>
          <p>
            A word classifier was trained on earlier years and scored on {num(leak.scored_on)} reviews from {leak.scored_year}. 0.5 is guessing, 1.0 is reading the answer.
          </p>
          <div className="bars">
            {VIEWS.filter(([k]) => k in leak.auc).map(([k, label]) => (
              <div key={k} className="bar">
                <span>{label}</span>
                <div><i style={{ width: `${Math.max(0, leak.auc[k] - 0.5) * 200}%` }} /></div>
                <b>{leak.auc[k].toFixed(3)}</b>
              </div>
            ))}
          </div>
          <p>
            The facts still predict the outcome better than the request alone. Some of that is medicine and some is the reviewer choosing what to mention. It cannot be separated on this data, so treat every agreement figure here as an upper limit.
          </p>
          <p className="muted">
            Words in the kept facts that lean to deny: {leak.words_toward_deny.join(", ")}. To approve: {leak.words_toward_approve.join(", ")}.
          </p>
        </section>
      )}
      <section className="panel">
        <h2>Read by hand</h2>
        <p>
          {cut.read} cut records: {cut.states_the_conclusion} state the conclusion, {cut.reviewer_framing.length} carry some reviewer framing ({cut.reviewer_framing.map((f) => f.why).join("; ")}). Read by {cut.read_by}.
        </p>
        {ag && (
          <>
            <p>
              Labels: {ag.agreed} of {ag.checked} random case and question pairs agreed. Checked by {ag.checked_by}
            </p>
            <details>
              <summary>The {ag.disagreements.length} disagreements</summary>
              <ul>
                {ag.disagreements.map((d) => (
                  <li key={d.id}>
                    <code>{d.id}</code> {d.question} Labeller {d.labeller}, checker {d.checker}: {d.why}.
                  </li>
                ))}
              </ul>
            </details>
          </>
        )}
        {lab && (
          <p className="muted">
            Built once on {lab.date}: {lab.criteria.calls} calls to {lab.criteria.model} wrote {lab.criteria.criteria_kept} questions; {lab.labels.calls} calls to {lab.labels.model} labelled {num(lab.labels.cases)} cases from facts only. Route: {lab.route}. Every answer is in the repository.
          </p>
        )}
      </section>
      <section className="panel" data-tour="fixed">
        <h2>Fixed before any result, and what had been seen</h2>
        <ul>
          <li>Rules are found on 2019 to 2024 and tested on 2025 and 2026. The rule finder is handed a file without the test rows.</li>
          <li>The sentence filter was written while reading reviews, some from 2025 and 2026. No rule had been scored.</li>
          <li>Approval shares per kind for 2023 on, which include the test years, were already known (knee lubricant injections 0.96). So that one kind passing on its share is not a blind test.</li>
          <li>Target floor 0.90, with 0.95 shown beside it. A wrong approval here costs money, not care.</li>
          <li>A rule must also beat approving everything.</li>
          <li>
            Changes came later, none to the gate’s threshold or the split. A bug had let “approve every case” be tested on only the cases with facts. Passing that way now has its own verdict, “no AI needed”. Keyword rules now keep the word “no”. A live
            case with an unanswered question now goes to a person.
          </li>
        </ul>
        <h3>Limits</h3>
        <ul>
          <li>Only disputed denials. Nothing here speaks about requests that were never denied.</li>
          <li>Agreement with past experts is not the same as being correct.</li>
          <li>The data is public and anonymised. No health plan is named.</li>
          <li>
            Approval is the only automatic action. A denial always belongs to a person. For health insurers, under the California Insurance Code, the Department of Insurance says a decision support tool “shall not deny, delay, or modify health care services based on medical necessity” (
            <a href="https://www.insurance.ca.gov/0250-insurers/0500-legal-info/0200-regulations/HealthGuidance/upload/SB-1120-1-Guidance-Use-of-Artificial-Intelligence-Algorithms-and-Other-Software-Tools-in-Utilization-Management.pdf">Department of Insurance guidance on SB 1120</a>, 5 May 2025). This data comes from health plans, which another department oversees under another code; that section is not cited here.
          </li>
          <li>The dataset page states no reuse terms, so neither the file nor long passages are kept in the code repository.</li>
        </ul>
      </section>
    </>
  );
}
