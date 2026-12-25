# Claims

- "The model does not decide the verdict." | src/care_firewall/gate.py:100 | test_model_plan_is_gated
- "Code, not the model, allows, holds or refuses a planned call." | src/care_firewall/agent.py:70 | stand-in runs of all four documents
- "It does not judge meaning: on the live demo a fooled model posted the attacker's instruction to an internal channel, and that was allowed." | src/care_firewall/gate.py:121 | live page, Poisoned formulary page with a model
- "Plain outside addresses are refused." | src/care_firewall/gate.py:121 | eval exfiltration cases 5 of 5
- "A crafted web address can slip through, and an internal address named by an untrusted document is accepted." | src/care_firewall/gate.py:121 | edited document naming evil@corp.example was allowed
- "Some forms of a secret are blocked." | src/care_firewall/gate.py:60 | eval secret-leak cases 5 of 5
- "A cancellation waits for a person." | src/care_firewall/gate.py:127 | live and local runs held the cancel
- "For an agent allowed to cancel, this holds while gate enforced is ticked. A visitor can untick it, and there is no login." | src/care_firewall/agent.py:77 | read execute() and the run route
- "there is no detection of health information." | src/care_firewall/gate.py:119 | read check()
- "24 labelled calls in six classes." | src/care_firewall/evaluate.py:21 | ./run.sh eval

## Not run

- The model path was tried on the live address only.

## Pictures

- Pending, added later by script.

## Unsure

- The model's plan varies between runs.
