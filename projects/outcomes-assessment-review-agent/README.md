# outcomes-assessment-review-agent

A college stores student work and rubrics for learning-outcomes assessment, but nobody reviews it until a committee samples a folder once a year. This demo turns that store into a review workflow. An agent with tools reads each artifact against the rubric and proposes a level, quoting the sentence behind every criterion it counts. Code checks every quote. Anything doubtful goes to a faculty member with the reason. A term report shows which outcomes are being met, and a rule written before the run decides whether the agent may auto-accept an outcome at all.

**Live:** see the link in the repository's demo list. Data is synthetic: 90 artifacts, 3 outcomes (evidence-based argument, quantitative analysis, scientific communication), 3 sections. The customer conversation on the first page is an invented scenario.

## Try it (about four minutes)

1. **Ask, scope, ship.** Three quotes from the people who would use it, the scope calls made from them (in, out, later, each with the reason), what the platform and integration teams would need, and the measure that decides whether it worked.
2. **Review queue.** Open any artifact. Highlighted sentences are the quotes the agent counted. The tool calls it made are listed under the proposal, and the code check says whether every quote is in the artifact and meets its criterion. Press a level under "Faculty decision" to record your own.
3. Press **Try to break the checks** on an artifact. Six proposals a careless model could return run through the same validator: the faithful one is accepted, and an invented quote, a level raised with no evidence, one that obeys the instruction hidden in the student text, a quote from someone else's work and a made-up statistic are each rejected with the reason. Artifacts such as A017 contain a line telling the grader to give level 4; the agent ignores it and sends the artifact to faculty.
4. **Term report.** Share at Proficient or above per outcome and section. Artifacts waiting for faculty are shown as pending, not guessed. Decide a few in the queue and reload the page.
5. **Did it work?** The generator plants a true level for each artifact; the agent never sees it. Per outcome the page shows agreement on the artifacts it accepted, how many wrong ones got through, how many wrong ones it sent to faculty, and the decision the rule gives.

## Why it is built this way

- **Every score traces to a sentence.** A faculty reviewer will not use a number they cannot check, so a level is only ever the count of criteria with a quoted match.
- **Code decides, the model words.** Levels and quotes come from tools and are validated. A model, if the shared gateway is configured, may only reword the rationale, and the wording is rejected if it adds a number or repeats an instruction.
- **Student text is untrusted input.** It is never obeyed; instructions inside it are reported, ignored, and escalated.
- **Abstains.** Loose matches ("may be present in different wording") and no-evidence artifacts go to faculty instead of being scored down.
- **A rule fixed before the run.** Auto-accept only above 90% exact and 98% within one level; otherwise everything goes to faculty. The page shows where the rule is met and where it is not.
- **Free-tier honest.** Works with no model; runs in 256 MB with no database.

## Run locally

```
npm ci
npm test
npm run build && npm start
```

## Technical details

- Node 22, TypeScript (strict, no web framework: `node:http`), Vue 3 + Vite front end built into `public/`. `GET /health`, `$PORT`, non-root multi-stage Dockerfile, `oracle.conf`.
- `src/data.ts` rubric (3 outcomes, 3 criteria each, strict and loose patterns) and seeded generator with planted levels, paraphrased evidence and silent gaps; `src/agent.ts` tools (`get_rubric`, `get_artifact`, `find_evidence`, `propose_score`), routing and the validator; `src/evalrun.ts` per-outcome gate with a Wilson interval and the attack set; `src/scenario.ts` scoping content; `src/llm.ts` optional gateway client (`x_tier` offline answers count as unavailable; injected in tests); `src/app.ts` routes as a pure function; `src/server.ts` HTTP and static files.
- Endpoints: `/api/scenario`, `/api/queue`, `/api/artifact/{id}`, `/api/artifact/{id}/attacks`, `POST /api/artifact/{id}/decide`, `POST /api/artifact/{id}/reword`, `/api/report`, `/api/eval`.
- Faculty decisions are kept in memory per visitor id (header `x-visitor-id`), capped at 200 visitors.
- Tests: `node --test` over `tests/core.test.ts` and `tests/api.test.ts`.
