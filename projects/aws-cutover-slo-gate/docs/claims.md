# Claims

- "Slowness alone can roll a service back." | src/cutovergate/canary.py:18 | ran canary.run for evidence-search at 5%: availability burn 0.0 with no page, latency burn 89.85 paged at minute 5, ROLL_BACK
- "Latency has its own target next to availability, so the slow search fails while its errors stay normal." | src/cutovergate/canary.py:92 | same run; the fault changes only the latency scale
- "Limit: the slow share is estimated from a sample of up to 120 requests a minute." | src/cutovergate/canary.py:19 | read the code
- "A rollback needs two windows to agree." | src/cutovergate/slo.py:25 | ran first_page_minute on an all-clean hour: no page
- "The 1 hour burn rate (so far) and the 5 minute burn rate must both reach 14.4 at the same minute." | src/cutovergate/slo.py:25 | read the code; ran first_page_minute on test inputs
- "Limit: it looks from minute 5 onwards, so an early spike that has already ended can still roll the step back." | src/cutovergate/slo.py:23 | 3 minutes of total failure then 57 clean: paged at minute 5 and decide returned ROLL_BACK
- "Quiet traffic is not a pass." | src/cutovergate/slo.py:39 | Member report export at 5% on the live page: HOLD, 180 requests
- "With fewer than 1000 requests on AWS and no alert, the step reads HOLD." | src/cutovergate/slo.py:39 | canary.run for report-export at 5% and 25%: HOLD
- "Limit: after a hold below 100 percent, the page still offers the next, larger share." | src/cutovergate/web/index.html:151 | on the live page after the hold the button read "Shift 25% to AWS and check 1 hour"
- "A pipeline can use the same gate." | src/cutovergate/__main__.py:16 | python -m cutovergate --service safety-alert-feed --weight 5 printed ROLL_BACK, exit 1
- "`python -m cutovergate` calls the same function as the page and exits 1 on hold or roll back." | src/cutovergate/__main__.py:18 | exit code from the run above; report-export hold covered by the return line
- "Limit: it judges one step and does not remember the steps before it." | src/cutovergate/__main__.py:16 | read the code
- "The banner reads ROLL BACK at 5%, and says AWS is spending error budget 90 times faster than allowed." | src/cutovergate/slo.py:38 | live page, step 1
- "Twenty four amber database queries cross the link back to on-premises, one per search result." | src/cutovergate/canary.py:43 | live page: 24 trace rows marked on-premises
- "**Data:** four invented services." | src/cutovergate/services.py:31 | read the code

## Not run

- Nothing skipped. Try it was done on the live address. The Run it block was run in a copy of the folder, without opening the local page in a browser.

## Pictures

pending

## Unsure

none
