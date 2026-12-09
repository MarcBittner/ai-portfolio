# Red-team finding review desk

An AI red team is good at producing findings and bad at telling which ones matter. This desk sits between it and engineering. It replays each finding against a payments API, throws out the ones that do not work, grades the rest from what the replay actually did, writes a ticket an engineer can fix without a meeting, and turns each attack into a pull-request check.

Live demo: https://redteam-finding-review-desk.demo.tanglement.ai

![The desk with a confirmed finding open](docs/screenshot.png)

The API is a small TypeScript stand-in with flaws planted on purpose. All names and money are made up.

## Try it (about 3 minutes)

1. **Open RT-102.** The red team graded it Low ("accepts unexpected values"). The replay sends a negative amount and the sender's balance goes up. It is Critical, with the ticket and the fixed code underneath.
2. **Open RT-106.** The red team graded it Critical SQL injection. Four payloads return nothing that is not the caller's own. It is closed as a false positive, with the reason.
3. **Open RT-104.** An "informational" missing rate limit turns into an account takeover. The ticket carries the code fix and an edge rate-limit rule in Terraform as a second layer.
4. **Run the PR gate** on "The quick patch". A lock keyed on the request id and a per-address limit both look fine in review, and the gate still blocks the merge.
5. **Draft the message to the engineer** with the model.

## Why it is built this way

- **Replay before reading.** A finding is a claim about behaviour, so it is checked by running it, with a normal-use request as a control.
- **Severity comes from evidence.** Money moved, data crossed between customers, accounts taken, and whether sign-in was needed. The scanner's wording does not count.
- **A fix is proven by the same attack.** The check that confirmed the bug is the check that gates the merge.
- **The model phrases, code decides.** The model only drafts the note to the engineer. A draft that adds a number or reverses the verdict is discarded, and the page says who wrote what it shows.

What it does not do: crawl a real codebase or cloud, or invent new attacks. The eight findings and their replay scripts are written by hand.

## Technical details

- TypeScript on Node 22, run directly (type stripping), no runtime dependencies.
- `src/target.ts` the flawed API with a current, quick-patch and fixed version of each risky handler. `src/findings.ts` replay scripts. `src/review.ts` verdict, severity, ticket, gate. `src/note.ts` model call and grounding check.
- Severity: points for observed impact plus reachability; 9 or more is Critical, 7 or more High.
- Model calls go through `LLM_GATEWAY_URL`; without it the page shows a template.
- Edge rules are Cloud Armor Terraform text in the ticket. They are not applied or validated against a cloud project.

```
npm install
npm run typecheck
npm test
npm start          # http://127.0.0.1:8080
```
