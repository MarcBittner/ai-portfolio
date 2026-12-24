# agent-merge-rights

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://agent-merge-rights-demo.tanglement.dev

![main screen](docs/screenshot.png)

A platform team wants more changes to be written by coding agents. The fear is a change that passes every test, merges at night, and leaves callers on hold because nobody tested the timeout. This demo makes small wrong changes to the code, one at a time, and runs the tests. Where the tests notice nearly all of them, an agent may merge alone. Everywhere else a person must approve, and the wrong changes that got through are the reason. The sample repository and its merge history are invented.

## Try it

1. Press **Show me the wrong change that got through**, then **Run all tests on it**. A transfer timeout of 20 seconds became 200. All tests pass, and every line of the file is covered.
2. Press **Use the stored test**. It passes on the correct code and fails on the wrong change. Then press **Measure again**. In `call-transfer` agents may now merge, and the sentence at the top changes.
3. Open **Merge requests** and press **Run the gate** on each of the five. One merges, one is blocked because its edited tests notice less, and three wait for a person.
4. Open **Rights** and press **Make one test flaky**. The test is named and `webhooks` loses its right. Press **Fix it with the stored patch** and the right comes back.
5. Open **Take it with you** for the rights file, the code owner section, the CI job and the next five tests.

## Why it is built this way

- **Wrong changes, not line coverage.** In the part `reports` the tests run every line and notice almost nothing. Coverage says that a line ran. This says whether somebody would notice if it were wrong.
- **The rule is strict and can be read.** A part needs at least 30 tried changes, and the lower end of the 95 % interval of the share caught must be above 80 %. So 6 of 6 is too little to judge. CI, infrastructure, secrets, payments and the rights file are a fixed list. They never qualify.
- **Weakened tests are found by running.** When a request edits tests, the old code is measured with the old tests and with the edited ones. What was caught before and is not caught now blocks the request. This finds loosened, skipped, mocked and removed checks without looking for words.
- **A small engine for the page, Stryker for real repositories.** All changes are compiled once, each behind a switch, so a visitor sees a new right in seconds. For a real repository the command reads the report of Stryker. On the changes both tools make, a test requires 95 % agreement. See [the comparison](docs/COMPARED-WITH-STRYKER.md).

## Technical details

- TypeScript in strict mode, React, Vite, Vitest, Node 24. The TypeScript compiler API makes eight kinds of change.
- The code of the sample and the tests of a visitor run in Web Workers in the visitor's browser. These workers cannot reach the network. The server has no route that runs code and keeps nothing.
- On your own repository, after `npm ci && npm run build` here:

  ```sh
  node dist/cli.js rights --repo . --stryker reports/mutation/mutation.json --since 90d
  ```

  It prints the table and writes `agent-rights/` with the rights, code owner rules, a GitLab CI job and the next tests. The command `gate` is what the CI job runs. It reads the rights from the target branch, never from the request.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint that suggests a test. The suggestion counts only if it runs as it should. Without it the stored test is offered.
- Cost: measuring takes many test runs. The job measures the whole repository at night and only the touched parts in a merge request. It keeps results by content.
- The tests cover the exact list of changes for ten small functions, the rule, weakened tests, the five merge requests through the page's code and the command, the generated job under `gitlab-ci-local`, the flaky test, the endless loop, the stored Stryker report and the limits of the server.
- Limits: it does not say that code is correct. It cannot find a wrong requirement. A flaky test is found if it depends on the time of day, others only by luck. Stryker does not change numeric constants, so a test loosened only on a constant can slip past the gate with `--engine stryker`. The built-in engine knows Vitest tests without fake timers and without a DOM. A merge request can edit the pipeline that checks it, so keep Code Owner approval on `.gitlab-ci.yml`.
- Not included: running agents, a live GitLab connection, Python repositories (next, the report format is the same).

```sh
docker build -t agent-merge-rights . && docker run -p 8080:8080 agent-merge-rights
```
