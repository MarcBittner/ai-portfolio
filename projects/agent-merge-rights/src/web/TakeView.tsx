import type { Policy } from "../core/policy.ts";
import type { Outlook } from "../core/rights.ts";
import { tell } from "../core/sentences.ts";
import { ciJob, codeOwners, type EngineName, nextTests, rightsFile } from "../core/takeaway.ts";
import { TakeFile } from "./ui.tsx";

export function TakeView({ policy, view, engine }: { policy: Policy; view: Outlook; engine: EngineName }) {
  return (
    <>
      <section>
        <h2>The next five tests</h2>
        <p>Ordered by how many merge requests each one unlocks. We assume that one test can cover the open changes of one function.</p>
        {view.tests.length === 0 && <p>No missing test would add merge requests.</p>}
        <ol className="next">
          {view.tests.slice(0, 5).map((test) => (
            <li key={`${test.file} ${test.place}`}>
              <strong>{test.part}</strong>: test <code>{test.place}</code> in <code>{test.file}</code>. Worth {test.unlocks.toFixed(1)} merge requests. It has to notice {test.catches} of {test.changes.length}, first: {tell(test.changes[0]!)}.
            </li>
          ))}
        </ol>
        {view.steps.length > 0 && (
          <div className="box">
            <table>
              <caption>The working: further catches needed, divided into the merge requests they unlock</caption>
              <thead><tr><th>Part</th><th>Caught</th><th>More needed</th><th>Unlocks</th><th>For each catch</th><th>Covered then</th></tr></thead>
              <tbody>
                {view.steps.map((step) => (
                  <tr key={step.part}><th scope="row">{step.part}</th><td>{step.caught} of {step.tried}</td><td>{step.needed}</td><td>{step.unlocks}</td><td>{(step.unlocks / step.needed).toFixed(2)}</td><td>{step.coveredAfter} of {view.requests}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      <section>
        <h2>Files for your repository</h2>
        <TakeFile name="agent-rights/rights.json" note="the rights file" text={rightsFile(policy)} />
        <TakeFile name="agent-rights/code-owners.txt" note="the code owner section" text={codeOwners(policy)} />
        <TakeFile name="agent-rights/gitlab-ci.yml" note="the CI job, and the one for the night" text={ciJob(engine)} />
        <TakeFile name="agent-rights/next-tests.md" note="the missing tests" text={nextTests(view)} />
      </section>
      <section>
        <h2>What it costs</h2>
        <p>Measuring takes many test runs. So the job measures the whole repository at night, and only the touched parts in a merge request. The same content is not measured twice.</p>
      </section>
    </>
  );
}
