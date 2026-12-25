# Claims checked

- "A draft posts nothing." | src/hoa/agent.py:196 | app run: unit 103 stayed $570 until Approve, then $595
- "Approving a late fee adds the $25 charge, and approving the same draft again adds nothing." | src/hoa/agent.py:204 | pytest test_late_fee_posts_once_and_only_after_approval passed
- "An unposted bank deposit stops the draft." | src/hoa/agent.py:98 | app run: unit 104 gave "No draft"
- "The model's answer is spot checked." | src/hoa/agent.py:73 | pytest test_invented_figure_is_rejected passed
- "A model's choice of draft must match the wording rules." | src/hoa/agent.py:52 | pytest test_model_cannot_escalate_to_an_action passed
- "The limit: the rules read "Was a late fee charged to unit 103?" as a request for a draft." | src/hoa/agent.py:38 | asked it with no model: a late fee draft was made
- "Approvals: Drafts to approve or reject, and the demo reset" | web/src/App.tsx:1 | app run
- "Open Data quality: unit 103's balance has gone up by the $25 fee." | src/hoa/agent.py:11 | app run: $570 to $595
- "Search: keyword (BM25), a vector made from the documents' own letter groups (not a neural model), and a fusion of the two." | src/hoa/search.py:22 | read
- "Payment plan: the draft spreads the balance over 6 months." | src/hoa/agent.py:115 | read
- "There are ten rule sections and ten test questions." | src/hoa/search.py:122 | app showed ten test questions

- "Privacy: with a model service set and the switch on, a question with a unit number from 100 to 199 standing alone, or one that matches a rule section, goes to that service with the visitor's address as the app sees it." | src/hoa/agent.py:38 | read rule_plan: a unit is \b(1\d\d)\b

## Not run

- Nothing in Try it was skipped.

## Pictures

Pending: taken later by a script.
