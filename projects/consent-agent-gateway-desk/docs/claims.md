# Claims checked for README.md

The app ran with no gateway, and again with a small fake gateway that returned plans written for the test. A browser script did the Try it steps on the first. Calls were also sent to `/mcp`.

- "The model proposes and code decides." | app/services/executor.rb:9 | The fake model planned delete_subject for the external assistant: denied, token lacks consent:subject_delete. It planned the draft and publish for the release agent: the draft ran, the gate stopped the publish.
- "A plan with a bad step is dropped whole." | app/services/planner.rb:24 | The fake model planned drop_db and get_banner_config: rejected, and keyword rules made the plan.
- "The publish gate tests the opt-out signal in each region." | app/services/publish_gate.rb:10 | Drafts that ignore the signal in US-CA and EU were refused. A draft with EU in notice mode was published.
- "A delete needs human approval." | app/controllers/mcp_controller.rb:27 | Called delete_subject over /mcp with an approved field: denied. On the page: denied, then allowed with the box ticked.
- "The scan stops card numbers and some keys." | lib/sensitive_guard.rb:5 | Scanned the sample text: block. Fed bin/guard an AWS key: exit 2. Fed it an email address: exit 0 and a note.
- "It gets 8 of 10 test inputs right." | app/services/eval_set.rb:14 | Ran the eval task: guard 8/10, known misses 2, authorization 8/8.
- "Seven tools with the permission each needs, and five agents" | app/services/catalog.rb:8 | Counted both lists.
- "Eight access decisions and ten scan inputs, with the two known misses" | app/services/eval_set.rb:16 | Counted the rows on the Eval screen.

## Not run

- The live demo: this network refuses the address. The steps ran on a local copy.
- A real model: no gateway was available, so only the fake one answered.
- The Docker build: no image was built.

## Pictures

- docs/main.webp and docs/after.webp are pending.

## Unsure

- Whether the live demo has a gateway set could not be seen from here.
- scripts/live-urls.json lists another host name for the live demo than the one linked here. Neither could be opened.
