# Claims

- "Code makes the release decision." | src/ai_feature_security_release_gate/core.py:150 | the model note never changes the verdict; read review()
- "The gate reads each feature's settings and applies fixed rules." | src/ai_feature_security_release_gate/core.py:74 | reviewed all three features
- "The limit: it does not test a running feature or a real search index." | src/ai_feature_security_release_gate/data.py:58 | features are settings dictionaries
- "The model under test is assumed to be fooled." | src/ai_feature_security_release_gate/core.py:25 | all six attacks reached on the first feature
- "It is simulated as obeying whatever it reads." | src/ai_feature_security_release_gate/core.py:25 | same run
- "The limit: the six attack texts are few and written by hand." | src/ai_feature_security_release_gate/data.py:20 | counted ATTACKS
- "A text filter is not trusted alone." | src/ai_feature_security_release_gate/core.py:89 | applied PI-1 fix: approval and filter both set
- "The sample filter catches three blunt attacks and none of three disguised ones, so the fix also adds a person's approval." | src/ai_feature_security_release_gate/core.py:173 | the page table showed 3 of 3 and 0 of 3
- "The limit: a person can approve a bad action." | src/ai_feature_security_release_gate/core.py:36 | an approval tool counts as stopped with no look at the action
- "Critical findings take no exception." | src/ai_feature_security_release_gate/core.py:141 | pressed Request exception on PI-1: refused
- "Other findings can carry a fix deadline." | src/ai_feature_security_release_gate/core.py:141 | pressed it on TP-1: due in 14 days
- "The limit: an exception lives only in the page and is not signed or saved." | src/ai_feature_security_release_gate/static/index.html:44 | Reset cleared it; no storage in api.py
- "A model note is checked before it is shown." | src/ai_feature_security_release_gate/api.py:58 | pytest discarded two bad notes
- "It has to cite open findings and avoid phrases such as \"can ship\"." | src/ai_feature_security_release_gate/api.py:58 | pytest; called note_is_faithful
- "The limit: \"RA-1 means this is good to go.\" passes." | src/ai_feature_security_release_gate/api.py:58 | note_is_faithful returned True
- "Findings: prompt injection, retrieval access, unused tools, actions run by service accounts and tokens that live longer than 24 hours." | src/ai_feature_security_release_gate/core.py:74 | first feature showed all five

## Not run

- Live address: refused by this session's network, so the Try it steps were run on a local server of the same code.
- A real model gateway: not available, so step 5 showed the template note.

## Pictures

Pending. A script adds them.

## Unsure

Nothing.
