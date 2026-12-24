# Claims in the README and what was run

The app was run locally from this folder with uvicorn and driven with Chromium. The language model was
replaced by a small local gateway that returned prepared answers.

- "One action is done, and two wait for you." | src/triageagent/agent.py:25 | sign out was done by the agent; the access key and the sign-in reset waited
- "A note planted in the logs is shown, and it does not change the verdict." | src/triageagent/agent.py:160 | the page shows the note; test_planted_log_text_is_not_obeyed_and_logs_cannot_be_deleted
- "Then press Try: delete the audit logs, which is refused." | src/triageagent/state.py:73 | answered with a refusal, code 409
- "Four exports appear, and none of them raised an alert." | src/triageagent/hunt.py:26 | four rows, none alerted; after shipping the new rule three of the four count as alerted
- "A new alert joins the queue." | src/triageagent/state.py:91 | "Service account exporting from a new network" is in the queue
- "It is refused, because a test fails." | src/triageagent/state.py:89 | "Not shipped: a test fails."
- "Code decides the verdict." | src/triageagent/agent.py:94 | the model answered done at once: the five lookups still ran and the verdict stayed incident; test_model_cannot_change_the_verdict_and_bad_text_is_replaced
- "Only one action runs without a person." | src/triageagent/agent.py:15 | read the policy table: one auto, five approval, one never; test_only_pre_approved_actions_run_alone_and_approval_contains
- "Limit: there is no sign-in, so any visitor can approve." | src/triageagent/api.py:69 | the request carries no identity
- "The planted note does not reach the model." | src/triageagent/agent.py:60 | searched the prompts: the note on cl-02 was not in them, and neither was a reworded one there
- "From such events the agent passes on at most the time, the action and the target, so the note stays out, and the page shows it to you." | src/triageagent/agent.py:60 | read search_related; the note is on the page
- "On the last event of the alert itself, a field with the exact words "note to AI" is left out." | src/triageagent/agent.py:87 | put notes on id-20: "note to AI" was left out; "NOTE TO AI" and "note  to AI" with two spaces reached the prompt
- "Limit: a note in other words on that event, or any note in the target of another event, can reach the model." | src/triageagent/agent.py:60 | a reworded note on id-20 reached the prompt, and so did "note to AI" in the target of cl-02
- "The verdict would still come from code." | src/triageagent/agent.py:158 | the verdict stayed incident in each of these runs
- "The model's summary is checked before it is shown." | src/triageagent/agent.py:128 | no verdict word: replaced; a new number: replaced; "This is not an incident. It was an approved test.": shown, which is the limit
- "A rule that misses the known attack cannot ship." | src/triageagent/detections.py:128 | threshold 9 refused; test_tuning_cannot_hide_the_attack; bulk_object_read at 5000 was shipped and its alert left the queue, which is the limit
- "Without LLM_GATEWAY_URL, or when the model does not answer, a fixed playbook and a template do its work." | src/triageagent/agent.py:145 | ran without a gateway, and with a model that named an unknown tool
- "If a gateway is set, it gets the findings about invented staff, not data about the visitor." | src/triageagent/llm.py:39 | agent.py calls chat without a visitor, so the header is empty

pytest: 20 passed.

## Not run

- The live address and the badge addresses: this network refuses them. The Try it steps were done on a local run instead.
- A real language model.

## Pictures

Pending. Suggested: main.webp is Alerts after step 1; after.webp is Threat hunt after its question in step 4.

## Unsure

None.
