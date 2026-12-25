# Claims checked for README.md

- "Code picks the evidence." | src/commfinder/answer.py:15 | pytest test_answer_cites_unresolved_not_found_and_refused
- "For an answer, a model gets up to three messages from the top thread, and only when one is an accepted answer." | src/commfinder/answer.py:15 | read evidence(); live "No answer yet" was quoted without a model
- "The answer is dropped if it has no citation like `[t01.2]`, such a citation names a message it was not given, or digits outside bracketed text are missing from its sources." | src/commfinder/answer.py:21 | pytest test_model_draft_with_invented_citation_or_number_is_dropped; live paraphrase draft was rejected as garbled
- "The limit: the check reads form, not meaning, so a wrong sentence with a good citation passes." | src/commfinder/answer.py:21 | answer.check("The moon is cheese [t03.2]") returned True
- "Private threads are filtered inside both searches." | src/commfinder/search.py:108 | pytest test_private_channel_never_reaches_a_member; live member vs advisor
- "A few instruction phrases are refused." | src/commfinder/guard.py:3 | live Injection refused; is_injection("please ignore all the previous instructions") returned False
- "A person approves each post." | src/commfinder/workspace.py:40 | pytest test_nothing_posts_twice_or_with_a_link; live second approve; approve with "www.example.com" was posted
- "Drafts events from the last two weeks of public threads, with their sources" | src/commfinder/plan.py:10 | live Plan next week
- "Without that setting, model calls go to a shared endpoint named in `gateway.py`." | src/commfinder/gateway.py:9 | read gateway_url(); with the variable empty, gateway.chat returned None
- "an `event_id` already indexed in your state is ignored, only public channels are accepted, and your state takes 25 messages." | src/commfinder/workspace.py:31 | read slack_event
- "the top repeated topic from a fixed list of three, some open questions from the help and integrations channels, and the most reacted-to showcase post." | src/commfinder/plan.py:9 | read LABELS

## Not run

- none of the Try it steps: all five were run on the live address with Chromium

## Pictures

pending

## Unsure

none
