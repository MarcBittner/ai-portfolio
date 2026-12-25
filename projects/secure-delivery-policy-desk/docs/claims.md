# Claims

- "The model is off unless you tick the box." | src/deliverydesk/api.py:96 | read push(): use_llm defaults to false
- "A block message has to contain each file name, and a fix description the advisory and new version." | src/deliverydesk/autofix.py:71 | read check_text() and the lambda in push()
- "The limit is 3 percent false blocks and 2 extra minutes a build, on 60 invented builds." | src/deliverydesk/policy.py:75 | read GATE
- "A change to the workflow file, a dropped required check or a missing rollback is reported." | src/deliverydesk/autofix.py:53 | live eval: unsafe proposals refused 6 of 6
- "A new request on a listed high finding gets at most 14 days." | src/deliverydesk/exceptions.py:9 | live page: 30 days rejected
- "A request with no finding states its own severity, so the day limits can be avoided." | src/deliverydesk/exceptions.py:20 | Registry().request with severity "nosuch", expiry 2099: approved
- "A line containing a placeholder word such as \"example\" is skipped, even if it holds a real key." | src/deliverydesk/secretscan.py:40 | scan_diff of a key line with "# example": no finding
- "Exceptions: the replay ignores them unless you tick the suppression box, which drops rules excepted 3 or more times across 2 or more repositories." | src/deliverydesk/exceptions.py:58 | read repeated() and promote(); second reader replayed it
- "Repositories and delivery paths against the six checks" | src/deliverydesk/data.py:9 | live page
- "Replays 60 recorded builds under a new setting" | src/deliverydesk/policy.py:48 | live page

## Not run

None. The five Try it steps were run on the live address with Chromium; setup, tests and eval ran here.

## Pictures

Pending.

## Unsure

Nothing.
