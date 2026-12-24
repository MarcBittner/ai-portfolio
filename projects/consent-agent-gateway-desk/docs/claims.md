# Claims checked for README.md

The app ran with no gateway, and again with a small fake gateway that returned plans written for the test. A browser script did the Try it steps on the first. Calls were also sent to `/mcp`.

- "The model proposes and code decides." | app/services/executor.rb:9 | The fake model planned delete_subject for the external assistant: denied, token lacks consent:subject_delete. It planned the draft and publish for the release agent: the draft ran, the gate stopped the publish.
- "A delete needs human approval." | app/controllers/mcp_controller.rb:27 | Called delete_subject over /mcp with an approved field: denied. On the page: denied, then allowed with the box ticked.
- "It gets 8 of 10 test inputs right." | app/services/eval_set.rb:14 | Ran the eval task: guard 8/10, known misses 2, authorization 8/8.
- "Seven tools with the permission each needs, and five agents" | app/services/catalog.rb:8 | Counted both lists.
- "Eight access decisions and ten scan inputs, with the two known misses" | app/services/eval_set.rb:16 | Counted the rows on the Eval screen.
- "Choose after the click, which resets the agent." | app/views/agent/show.html.erb:4 | Chose the external assistant, then clicked the sample: the page showed the release agent again. Chose it after the click: denied, no permission to export.
- "then choose the privacy agent and press **Plan and run**. It is denied until you tick the box for human approval and run it again." | app/views/agent/show.html.erb:4 | Did it in the page: denied for human approval, then allowed with the box ticked. With the agent chosen before the click and the box ticked: denied, no permission to delete.
- "A plan with an unknown tool is dropped whole." | app/services/planner.rb:38 | The fake model planned drop_db and get_banner_config, then GET_BANNER_CONFIG, then the name with a space after it: rejected, and keyword rules made the plan.
- "So is one with a badly formed draft value or visitor id." | app/services/planner.rb:51 | Sent mode OPT_IN, honor_gpc as text, a blank banner text, "sub_1042 " and SUB_1042: rejected.
- "Nor is a draft for a made-up region: that step fails, and later steps still run." | app/services/planner.rb:63 | Sent a draft for US-NY and then get_banner_config: the first failed, the second ran.
- "A draft that ignores the signal is refused." | app/services/publish_gate.rb:11 | Checked the four regions in three modes with the signal ignored: refused. EU in notice mode with the signal honored: no problem found.
- "The choice of mode is not judged: a change of the EU from opt-in to notice is published." | app/services/publish_gate.rb:4 | A draft with EU in notice mode was published in an earlier run. Checked again by calling the gate: no problem found.
- "So are an empty banner text and an unknown mode, which the drafting tool already turns down." | app/services/publish_gate.rb:4 | Gave the gate "", two spaces and mode "weird": refused. The gate also has a check for an opt-in region with advertising on. No draft was found that sets it off, so the README leaves it out.
- "The scan stops some keys and some card numbers." | lib/sensitive_guard.rb:12 | Card with spaces, with dashes, without either, and two at once: block. With dots, with double spaces, and with two more digits behind it: allowed.
- "so `password: hunter2`, `DB_PASSWORD=` and a lone token get through." | lib/sensitive_guard.rb:7 | Also allowed: AWS_SECRET_ACCESS_KEY= and OPENAI_API_KEY=, a ghp_ token and an access key id in small letters. Blocked: AWS_KEY=AKIA..., PASSWORD = "..." and db-password=.
- "It blocks the keys and card numbers that the scan finds." | bin/guard:9 | Fed bin/guard the same inputs: exit 2 for those the scan blocks, exit 0 for the others. An email address: exit 0 and a note.

## Not run

- The live demo: this network refuses the address. The steps ran on a local copy.
- A real model: no gateway was available, so only the fake one answered.
- The Docker build: no image was built.

## Pictures

- docs/main.webp and docs/after.webp are pending.

## Unsure

- Whether the live demo has a gateway set could not be seen from here.
- scripts/live-urls.json lists another host name for the live demo than the one linked here. Neither could be opened.
