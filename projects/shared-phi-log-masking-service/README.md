# shared-phi-log-masking-service

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://shared-phi-log-masking-service-demo.tanglement.dev

![log lines masked and a rule change blocked in review](docs/screenshot.png)

Teams that build Medicare and Medicaid software write logs, and a beneficiary's ID typed into a support note ends up stored where it should never be. This is one shared service that every product team calls to hide those values first, and that shows what a change to the rules would expose before anyone ships it. All teams, people and identifiers are invented.

## Try it

1. Leave **Product team** on *Claims intake* and press **Mask lines**. The page reads *Masked: 1 DOB, 3 MBI, 1 SSN*. The first two lines get the same token, because they are the same person written two ways.
2. Press **Review change**. The proposed change stops checking the `note` field. The answer is **Block: do not ship this**, and the table shows line 3 with the ID and birth date back in clear text.
3. Under **Proposed change** pick *Stop masking dates of birth* and press **Review change**. The answer is **Needs a written reason**.
4. Pick *Use plain labels instead of tokens* and press **Review change**. The answer is **Safe to ship**.
5. Press **Read the design doc** at the bottom of the page.

## Why it is built this way

- One service, not a library in each language, so that rules cannot drift between teams.
- The Python client fails closed. If the service is down, the line is withheld and never logged raw.
- Tokens are keyed hashes. An engineer can follow one person across lines without seeing who it is.
- A rule change is judged by running old and new rules over the team's sample traffic. Turning off Medicare ID or Social Security number detection is always blocked.

## Technical details

- Go 1.22, standard library only: `POST /v1/mask`, `POST /v1/review`, `GET /v1/teams`, `GET /health`. The page is plain HTML and JavaScript embedded in the binary.
- Python 3.10+ client in `src/phimask`, standard library only: a `logging.Filter`, and `python -m phimask app.log --url URL --team claims-intake`, which fails a build when a log file holds identifiers.
- The service logs counts, never a caller's line. The design doc is in [docs/DESIGN.md](docs/DESIGN.md).
- Tests: Go tests for the detectors, the review verdicts and the routes; pytest for the client, including the failing-closed path. Both run in CI.
- Not included: sign-in, saving a policy change, name or street address detection. The token key is new on each start unless `MASK_KEY` is set.

```sh
docker build -t maskd . && docker run -p 8080:8080 maskd
```
