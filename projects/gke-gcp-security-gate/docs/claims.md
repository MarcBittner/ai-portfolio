# Claims

- "The rules decide before the model is asked." | src/gcp_foundation/api.py:161 | POST /api/review runs planreview.review first, then explain_review; /api/explain builds the finding before the model call
- "A reply with a new figure of two or more digits is dropped." | src/gcp_foundation/explain.py:24 | explain.valid with "97 permissions." returned False; "only 5 risk, nine outages" returned True
- "Your pasted plan text is not sent to the model." | src/gcp_foundation/explain.py:48 | read explain_review: the prompt holds counts, verdict, line numbers and rule names only
- "Apply is refused without an approval." | src/gcp_foundation/api.py:113 | POST /api/apply without approval answered 409; POST /api/state with an unapproved applied list answered 200
- "The plan gate reads one line at a time." | src/gcp_foundation/planreview.py:49 | a one-line source_ranges with 0.0.0.0/0 was blocked; the same split over three lines passed
- "Five findings appear, including a database port open to the whole internet." | src/gcp_foundation/advise.py:118 | pressed button 1 in the local page: 5 findings
- "The rule now allows only the partner range, and four findings remain." | src/gcp_foundation/advise.py:89 | approve and apply in the local page: diff showed 203.0.113.0/24, note said 4 findings
- "The sample cluster plan is blocked for three reasons, each with its line number." | src/gcp_foundation/planreview.py:80 | button 4 in the local page: lines 7, 16 and 22
- "A sample or pasted plan, checked by ten rules" | src/gcp_foundation/planreview.py:14 | counted the RULES entries
- "Four controls, counted from the current estate" | src/gcp_foundation/sim.py:102 | button 5 in the local page showed four rows
- "A new key needs approval; the other nine block." | src/gcp_foundation/planreview.py:80 | read RULES: only sa_key has severity approval
- "A sentence that is not a plan passes too." | src/gcp_foundation/planreview.py:80 | review("hello world") returned pass
- "Scores the estate detectors and seven of the ten plan rules on labelled cases" | src/gcp_foundation/evaluate.py:120 | counted PLAN_POS entries: seven
- "No case covers the three GKE rules, and it is not a benchmark." | src/gcp_foundation/evaluate.py:120 | read PLAN_POS and PLAN_NEG: no GKE resource
- "A replaced key and ::/0 are also missed." | src/gcp_foundation/planreview.py:53 | second reader ran review() on each: pass
- "It quotes up to 160 characters of each match." | src/gcp_foundation/planreview.py:86 | read _hit: text[:160]
- "What they miss: in-place updates are mostly judged by the old value." | src/gcp_foundation/planreview.py:36 | second reader ran review() on such updates for six rules: pass

## Not run

- The live address: there is none; scripts/not-live-demos.txt records the demo as taken down.
- A real model gateway: the number check was run directly, without a gateway.

## Pictures

Pending; a script adds docs/main.webp and docs/after.webp.

## Unsure

Nothing.
