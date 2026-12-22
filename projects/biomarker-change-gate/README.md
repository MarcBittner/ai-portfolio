# biomarker-change-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://biomarker-change-gate-demo.tanglement.dev

![release gate screen](docs/screenshot.png)

A home-testing company turns lab values into results that customers read. Its engineers, and the coding agents they prompt, keep changing that code. A wrong unit or a lost row becomes a wrong result for a real person. This demo is the release process for such a team: every change goes from written spec to checks, review and a small trial release, and it stops where it fails. All data is invented.

## Try it

1. Press **Reset sample data**. With **CHG-101** selected, press **Run checks**. The agent's unit conversion is wrong: a high hs-CRP value reads 0.05, in range.
2. Press **Get agent revision**, **Run checks**, **Approve**, then **Release to canary**. It reads **Healthy, now live**.
3. Select **CHG-102** and press **Run checks**, **Approve**, **Release to canary**. Checks passed, but the canary reads **Rolled back automatically**: the lab sends `nmol/l` in lower case.
4. Select **CHG-104** and press **Run checks**. A table lists past results that would newly read high. Press **Approve** as Ana: it is refused, because Ana wrote the change.
5. Set **Acting as** to **Ben** and press **Approve**. That is Ben's third shadowed review. Set **Acting as** to **Ana** and press **Grant Ben** in the Team table. Set **Acting as** to **Chi**, press **Approve**, then **Release to canary**.

## Why it is built this way

- The review rule follows the effect, not the diff size. Past readings are replayed through the change, and if any result would change, two people review it and one holds clinical sign-off.
- Agent code gets the same gate as hand-written code, and the person who prompted the agent cannot approve it. Otherwise nobody independent has read it.
- A canary runs after the checks because checks only cover the cases someone wrote down. The fix for a rollback adds that case to the checks.
- Releasing one change sends the others back to checks, since what they were checked against has moved.
- Sign-off is earned by shadowing reviews and granted by the lead, so review does not stay with one person.

## Technical details

- TypeScript throughout: Express API, React 18 screen, bundled with esbuild. State is in memory, resets on restart and is shared by visitors.
- `src/pipeline.ts` normalises units, flags ranges and removes duplicates. `src/gate.ts` holds the review, canary and rollback rules and enforces them on the server.
- Tests (`node:test`) cover the blocked conversion, the approval rules, the rollback and its fix, and releasing every change in two orders.
- The agent's drafts and revisions are written in advance. No language model is called. The checks, replay and gates are real code.
- Not included: a git or CI server integration, sign-in, storage, real lab feeds, or clinical reference ranges. The ranges here are illustrative.

```sh
docker build -t biomarker-change-gate . && docker run -p 8080:8080 biomarker-change-gate
```
