import { NEVER, type Policy } from "./policy.ts";
import type { Outlook } from "./rights.ts";
import { tell } from "./sentences.ts";

export const rightsFile = (policy: Policy): string => `${JSON.stringify(policy, null, 2)}\n`;

const ownersPath = (pattern: string) => pattern.replace(/^(?!\*\*\/)/, "/").replace(/^\*\*\//, "").replace(/\/\*\*$/, "/");

export function codeOwners(policy: Policy, owners = "@your-group/approvers"): string {
  const allowed = Object.values(policy.parts).filter((part) => part.right === "agents");
  const list = [...Object.values(NEVER).flat(), ...policy.alsoNever];
  return [
    "# Made by agent-merge-rights. Copy both sections into CODEOWNERS.",
    "# The lines with ! need GitLab 17.10 or later. Require Code Owner approval on the protected branch.",
    `[A person approves] ${owners}`, "*", ...allowed.map((part) => `!/${part.path}`), "",
    `[Always a person] ${owners}`, ...[...new Set(list.map(ownersPath))], "",
  ].join("\n");
}

export type EngineName = "builtin" | "stryker";

export function ciJob(engine: EngineName): string {
  const measure = engine === "stryker"
    ? ["    - npx stryker run --reporters json", '    - node "$AGENT_GATE" rights --repo . --stryker reports/mutation/mutation.json --since 90d']
    : ['    - node "$AGENT_GATE" rights --repo . --since 90d'];
  return `# Made by agent-merge-rights. In .gitlab-ci.yml:  include: { local: agent-rights/gitlab-ci.yml }
# Put cli.mjs and run-worker.mjs into tools/agent-merge-rights/ on the target branch.
#
# Exit 0: an agent may merge. Exit 1: blocked. Exit 2: a person must approve. The last two stop the merge
# if the project setting "Pipelines must succeed" is on.
# If Code Owner approval is required on the target branch, you can add
#   allow_failure: { exit_codes: [2] }
# to agent-merge-gate, so that the approval of a person and not this job holds the request.
#
# A merge request can edit the pipeline that checks it. Keep Code Owner approval on .gitlab-ci.yml and agent-rights/.

agent-merge-gate:
  stage: test
  image: node:24
  rules:
    - if: $CI_PIPELINE_SOURCE == "merge_request_event"
  variables:
    GIT_DEPTH: "0"
  script:
    - if [ -f package-lock.json ]; then npm ci; fi
    # The tool of the target branch judges, not the copy in the request.
    - git archive "$CI_MERGE_REQUEST_DIFF_BASE_SHA" tools/agent-merge-rights | tar -x -C "$(mkdir -p .agent-gate && echo .agent-gate)"
    - node .agent-gate/tools/agent-merge-rights/cli.mjs gate --repo . --engine ${engine} --base "$CI_MERGE_REQUEST_DIFF_BASE_SHA" --head "$CI_COMMIT_SHA" --author "$GITLAB_USER_LOGIN" --metrics agent-gate-metrics.txt --cache .agent-gate-cache
  cache:
    key: agent-gate
    paths: [.agent-gate-cache/]
  artifacts:
    when: always
    reports:
      metrics: agent-gate-metrics.txt

# The whole repository, at night. Make a pipeline schedule for it. A person commits the new agent-rights/ folder.
agent-rights-nightly:
  stage: test
  image: node:24
  rules:
    - if: $CI_PIPELINE_SOURCE == "schedule"
  variables:
    GIT_DEPTH: "0"
    AGENT_GATE: tools/agent-merge-rights/cli.mjs
  script:
    - if [ -f package-lock.json ]; then npm ci; fi
${measure.join("\n")}
  artifacts:
    paths: [agent-rights/]
`;
}

export function nextTests(view: Outlook): string {
  const lines = ["# The next five tests", "", "Ordered by how many merge requests each one unlocks. One test per function is an assumption.", ""];
  view.tests.slice(0, 5).forEach((test, index) => {
    lines.push(`${index + 1}. ${test.part}: a test for \`${test.place}\` in ${test.file}. Worth ${test.unlocks.toFixed(1)} merge requests. It has to notice ${test.catches} of these:`);
    for (const change of test.changes) lines.push(`   - ${tell(change)} (line ${change.line})`);
  });
  if (view.tests.length === 0) lines.push("No missing test would add merge requests.");
  lines.push("", "The working:", "");
  for (const step of view.steps) lines.push(`- ${step.part}: ${step.caught} of ${step.tried} caught, ${step.needed} more needed, ${step.unlocks} merge requests unlocked, ${(step.unlocks / step.needed).toFixed(2)} for each catch.`);
  return `${lines.join("\n")}\n`;
}
