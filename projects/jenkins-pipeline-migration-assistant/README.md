# jenkins-pipeline-migration-assistant

Moving a team off Jenkins is mostly a trust problem: the new pipeline has to do what the old one did, and someone has to prove it. This tool converts a declarative Jenkinsfile into pipeline YAML, then reads the YAML back on its own and lists every behaviour as **kept**, **changed**, **left for a person**, **added**, or **lost**. Anything it cannot convert becomes a step that fails on purpose, never a silent skip. It also flags security gaps and plans a migration for a whole fleet of jobs.

**Live:** https://jenkins-pipeline-migration-assistant.demo.tanglement.ai (synthetic pipelines only)

## Try this (about 3 minutes)

1. **Convert.** The first sample, a Java service, is already converted. Read the diff: stages, the parallel checks, the retry, the branch rule and the approval carry over. Rows marked *changed* say what you must do (recreate secrets, pick approvers). The pipeline had no scan, so scan steps were added and are marked *added*.
2. **The hard one.** Click "Legacy pipeline". A shared library, a downstream job, a Groovy block, a Sonar plugin step and a Groovy `when` condition are listed as left for a person, and the model (or the code, if the model is off) says which to fix first. A `curl | bash`, a hard-coded password and a production deploy with no approval show as security findings.
3. **Fleet plan.** Open the second tab: 120 generated Jenkinsfiles converted by the same code, with how many convert on their own, what blocks the rest, and a three-wave plan with assumed hours.
4. **Eval.** Per-class precision and recall, and a gate that fails if any behaviour is lost.

## Why it is built this way

- **Code converts, code checks, the model ranks.** The converter and the diff are tested code. The model only picks which open item to fix first, and its answer counts only if it names a real item.
- **The diff does not trust the converter.** It rebuilds the behaviour from the YAML text alone. A test deletes a step and changes a command and checks the diff reports both as lost.
- **Failing loudly.** Unconvertible steps stay in the pipeline as steps that exit 1.
- **Honest limits.** One construct per line is expected (one-line blocks like `when { branch 'main' }` work). Scripted pipelines are rejected with a message. The YAML has not been imported into a live account here, and the fleet is generated.

## Run locally

```bash
./run.sh setup
./run.sh serve   # http://127.0.0.1:8031
./run.sh test
./run.sh eval
```

Set `LLM_GATEWAY_URL` for the model step; without it everything runs offline.

## Technical details

- Python 3.11, FastAPI, PyYAML, one static page; no database; 256 MB container on `$PORT`, `GET /health`.
- `jenkins.py`: line-based parser (triple-quoted strings protected, multi-line calls joined by bracket depth) for agent, environment (with `credentials()`), options, triggers, parameters, tools, stages, parallel, when, input, post, and the steps `sh`, `echo`, `withCredentials`, `timeout`, `retry`, `dir`, `junit`, `archiveArtifacts`, `input`, notifications, `stash`.
- `harness.py`: all Jenkins stages go into one CI stage as step groups, because Jenkins stages share a workspace and CI stages do not; an approval splits the run and the diff reports the new workspace. Credentials become `<+secrets.getValue()>`, build variables become expressions, `retry` becomes a retry failure strategy, `post` becomes status-conditioned groups, notifications become notification rules, cron and SCM polling become triggers. `read_back` extracts atoms (command, timeout, retry, secrets, image, junit, archive, when, approval, parallel, post status) from the YAML.
- `diff.py`: aligns Jenkins atoms with YAML atoms by (group, aspect, index). Equal is preserved; equal after documented rewriting, or needing user action, is changed; missing or different is lost; unconvertible is manual.
- `appsec.py`: rules for piped installers, literal secrets, unpinned images, no scan, and production deploys without approval.
- `fleet.py`: 120 seeded Jenkinsfiles built from feature flags; classes auto / assisted (1-2 manual items) / manual (3+ or any lost).
- `evaluate.py`: 4 labelled files plus the fleet's known features; gate requires precision and recall 1.0 and zero lost behaviours. These guard regressions on constructs the converter was written for; they do not measure coverage of a real fleet.
- API: `POST /api/convert`, `GET /api/fleet`, `GET /api/fleet/{id}`, `GET /api/samples/{id}`, `GET /api/eval`.
