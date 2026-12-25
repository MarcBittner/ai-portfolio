# Claims checked for README.md

- "The model proposes, code decides." | src/sitegw/api.py:120 | /api/task with a stubbed model, and on the live page: the proposed call was passed to Session.call and judged by decide
- "A model returns a tool name and arguments, then `decide` judges the call." | src/sitegw/llm.py:46 | parse keeps tool and args only; live run returned vms.get_clip and the gateway judged it
- "Runbooks are filtered before ranking." | src/sitegw/gateway.py:94 | pytest test_retrieval_filters_by_team_before_ranking: facilities-helper searching "installer badge dock" got only RB-12
- "Search keeps documents for the named site that the agent's team may read, then returns up to two." | src/sitegw/gateway.py:99 | same test; live search as alarm-triage returned VN-3 and RB-7
- "The agent's owner cannot approve its change." | src/sitegw/gateway.py:111 | live: dana refused, lee refused, sam approved; TestClient: lee refused on own grant, kim approved it, unknown name refused
- "Changes stop when the system behind them is down." | src/sitegw/domain.py:98 | live: Take down pacs, then d gave DENY with F1, a gave ALLOW with stale true
- "**Approval:** a badge access grant can be approved by anyone on the list of four except the agent's owner." | src/sitegw/domain.py:14 | TestClient: kim approved onboarding's grant_access
- "The answer is ALLOW, with names redacted." | src/sitegw/gateway.py:81 | live step 1: B-***13 and [redacted]
- "Runs 18 labelled cases through the rules" | src/sitegw/evaluate.py:9 | python -m sitegw.evaluate and the live button: 18 of 18
- "A session's log holds up to 100 entries, in memory." | src/sitegw/gateway.py:44 | pytest test_log_chain_detects_tampering
- "The app holds 100 sessions, so an old one is eventually forgotten." | src/sitegw/api.py:19 | read session()
- "A wrong address or an oddly shaped reply can fail the request." | src/sitegw/llm.py:32 | stubbed reply text 123: /api/task answered 500

## Not run

- Steps 1 to 4 and the Take down and evaluation buttons were run on the live address with Chromium. Step 5 was run with the default task text, not a typed one.

## Pictures

pending

## Unsure

none
