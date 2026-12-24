BACK 4

Seven of the ten projects have no false line. A browser was used: every Try it was walked on the live address, in a fresh session. Reviewed at commit `e21b43d1`.

| Project | False lines | Vague lines | Try it | Check |
|---|---|---|---|---|
| clinic-phone-agent-runtime | 1 | 2 | walked: ok (the live page lost its connection partway in some early walks; later ones held) | pictures missing |
| consent-gated-outreach-platform-lab | 2 | 0 | fails at step 3 | pictures missing |
| cross-border-order-sync-dlq-desk | 0 | 0 | walked: ok | pictures missing |
| databuddy-demo | 0 | 1 | walked: ok | pictures missing |
| deed-reader-clerk-queue | 0 | 3 | walked: ok on an empty queue; fails at step 1 when an earlier visitor approved the same deed | pictures missing |
| dental-benefits-verification-desk | 0 | 2 | walked: ok | pictures missing |
| deposition-errata-desk | 0 | 1 | walked: ok | pictures missing |
| instore-screen-pacing-desk | 0 | 1 | walked: ok | pictures missing |
| location-campaign-workspace | 0 | 1 | walked: ok | pictures missing |
| vendor-integration-hub | 1 | 2 | fails at step 5; step 1 also failed because a vendor had been left down | pictures missing |

"Pictures missing" is the only fault the check gives, on all ten: `docs/main.webp` and `docs/after.webp` do not exist on this branch or on main. The claims files say "Pending". The picture links are broken until they are added, and no picture could be reviewed. The check also reported the CI page and its badge on GitHub as 403. This session's proxy refused those two addresses, so they are not confirmed either way.

Install, build where there is one, tests and `npm start` worked for all ten. A non-engineer can follow the first lines of all ten.

## False lines

- `projects/clinic-phone-agent-runtime/README.md:45` | FALSE | "Words such as "chocolate" or "collapsed" lead straight to the vet." | "Collapsed" does. "Chocolate" alone does not: the rule needs a word such as "ate" or "swallowed" before it (`src/runtime.ts:151`). "My dog got chocolate" was answered with "Sorry, I didn't catch that". Say "ate chocolate".
- `projects/consent-gated-outreach-platform-lab/README.md:23` | FALSE | "Set the clock back to 14:00 and it is queued." | Setting the clock only changes the clock. The outbox stayed at 0 until **Send as acme** was pressed again (`public/index.html:59`, `src/platform.ts:134`). The step also never names that button.
- `projects/consent-gated-outreach-platform-lab/README.md:40` | FALSE | "the copy stays wrong until a newer change for that person or a reconcile." | Sending the lost change again repairs it too. On the live page **Deliver events in order** applied 1 change and left 0 rows different, with no newer change and no reconcile (`src/platform.ts:68-75`).
- `projects/vendor-integration-hub/README.md:25` | FALSE | "Then press **Hit free key 8x**: the last three calls answer 429, too many requests." | On the live address, 5 presses out of 5 gave 429, 429, 404: the eighth call got through. The page sends the calls one after another (`src/ui.ts`, function `hit`), and the key gets one call back per second (`src/api.ts:21`). Eight calls took about 1.3 seconds from here. It is true on a local copy and probably on a fast connection. Say "calls after the fifth start to answer 429".

## Vague lines

- `projects/clinic-phone-agent-runtime/README.md:46` | VAGUE | "A clinic outage does not lose or double a booking." | True for known callers. A caller the clinic does not know yet is passed to the front desk during an outage and no booking is kept (`src/runtime.ts:400-405`). The limit is missing.
- `projects/clinic-phone-agent-runtime/README.md:48` | VAGUE | "Phone and card numbers are cut from stored text." | True for the transcript. The raw words also stay in memory, in the key used to spot repeated messages (`src/api.ts:25`, `src/api.ts:51`).
- `projects/databuddy-demo/README.md:45` | VAGUE | "The signup rate of all visitors barely moved" | It fell from 8.1% to 7.0%. Give the two numbers. Also missing: an incident opens only when the errors or signup rate of all traffic raise an alert (`src/detect.ts:137-144`).
- `projects/deed-reader-clerk-queue/README.md:23` | VAGUE | "Each field passes." | Only if nobody approved this deed before. On the second run the seller field got 40% and approval was refused, because the tax roll already showed the new owners (`src/check.ts:38`). Begin the step with "Press **Start over** if it is shown, because visitors share one queue".
- `projects/deed-reader-clerk-queue/README.md:45` | VAGUE | "A tick is trusted" | Not for a parcel number that is not on the roll: approval is still refused (`src/store.ts:56-60`).
- `projects/deed-reader-clerk-queue/README.md:70` | VAGUE | "Any chat model behind a gateway address, optional" | The request sends no key and no model name (`src/llm.ts:10-13`), so the gateway must need neither.
- `projects/dental-benefits-verification-desk/README.md:36` | VAGUE | "says whether a wrong value came from this app or from the insurer" | It never says that nothing is wrong. On a clean, verified run it answered "Their side: ... the problem is in the payer's response" (`src/service.ts:66-68`).
- `projects/dental-benefits-verification-desk/README.md:85` | VAGUE | "a chat completions endpoint that needs no key" | No model name is sent either (`src/model.ts:11-15`), so an endpoint that requires one will not work.
- `projects/deposition-errata-desk/README.md:47` | VAGUE | "There is no way to reopen it except the demo reset." | A restart resets the data too, as line 88 says.
- `projects/instore-screen-pacing-desk/README.md:41` | VAGUE | "This works only while the campaign has dayparts left. After that the plays are owed." | Plays are also owed earlier, when no allowed screen has free time (`src/engine.ts:180`, `src/engine.ts:195`).
- `projects/location-campaign-workspace/README.md:82` | VAGUE | "a chat completions endpoint that needs no key" | The request always asks for a model named "auto" (`src/server/ask.ts:55`), so the endpoint must accept that name.
- `projects/vendor-integration-hub/README.md:21` | VAGUE | "Five vendors answer, each with a decision and a score, and the check ends as **completed**." | Only if all vendors are set to ok. Visitors share the settings and there is no reset button. **registry-lookup** had been left on down, so four answered and the check said needs_attention. After setting it to ok, the step worked. Tell the reader to set all five to ok first.
- `projects/vendor-integration-hub/README.md:42` | VAGUE | "At 40 waiting jobs the API answers 503" | A check is refused when its own jobs would pass 40. A full check has five jobs, so it is refused from 36 waiting (`src/engine.ts:62`).

## What the check should have caught

- `any ... endpoint` rule: it misses other wordings of the same claim, such as "any chat model behind a gateway" and "an endpoint that needs no key". It should match "model" and "gateway" too, and compare with whether the request sends a key and a model name.
- Shared demos: when visitors share state and Try it step 1 names no reset or starting state, give a warning. That would find deed-reader-clerk-queue and vendor-integration-hub.
- Quoted words said to trigger something ("chocolate"): ask for a claims line. This README line had no proof behind it.
- Try it results that depend on time or connection speed: a claims line proved only on a local copy should be marked "not proved live". That would point at vendor-integration-hub line 25.
- The other two false lines (consent-gated-outreach-platform-lab) need a person or a browser. A text check cannot find them.

## Notes

- Side effects on the live demos: the walks pressed the demo buttons and resets. In vendor-integration-hub all five vendors were left on ok; five permanent dead letters from step 4 remain, because the page cannot remove them.
- Refused in this session: only the two GitHub addresses named above.
- Time spent: about 20 minutes.
