# Claims

- "A proposal with a wrong action, volume for today or day count is rejected." | src/gate/domain.py:81 | pytest (16 passed); five bad proposals rejected on the live page
- "**The numbers are worked out again by code.**" | src/gate/domain.py:49 | Run it on all five cases on the live page
- "**Bad health pauses the send.**" | src/gate/domain.py:51 | Complaints went up and Complaints exactly at the line on the live page
- "Complaints over 0.30% or bounces over 5.00% make the computed plan a pause." | src/gate/domain.py:17 | read; 0.45% paused, 0.30% and 5.00% sent on the live page
- "**The smallest limit sets the pace.**" | src/gate/domain.py:53 | warm-up and provider-limit cases on the live page: 2,000 and 160,000
- "For a send, today's volume is the lowest of the eligible audience, the cap for the domain's age and the provider's limit over 8 hours." | src/gate/domain.py:53 | same
- "Five made-up campaigns" | src/gate/domain.py:39 | opened all five on the live page
- "Five wrong answers written by hand, to try against the checks" | src/gate/domain.py:103 | pressed all five on the live page
- "**Daily cap by domain age:** under 7 days 2,000, under 21 days 20,000, after that 200,000." | src/gate/domain.py:22 | read; day 5 case capped at 2,000
- "after 200 runs since a restart, new runs share one number and overwrite each other" | src/gate/api.py:60 | read by a second reader on the same service code: approve listed another case

## Not run

- The image build from the Dockerfile.

## Pictures

pending

## Unsure

None.
