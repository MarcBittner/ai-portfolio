# Claims

- "Restricted guidance is removed before scoring." | src/remediation/retrieval.py:87 | pytest test_restricted_documents_never_reach_a_developer passed for the four strategies
- "A developer's search ranks public documents alone." | src/remediation/retrieval.py:87 | live page: developer search results held no SEC chunk, lead results did
- "Each drafted line is compared with the chunks it cites." | src/remediation/agent.py:41 | pytest test_ungrounded_model_output_is_rejected passed
- "The word \"not\" is skipped, so a reversed line can pass, and so can a short unsupported sentence sharing a line with supported ones." | src/remediation/retrieval.py:16 | check() on "must not run as a non-root user" citing HG-01#1 gave groundedness 1.0
- "A person decides before a draft is approved." | src/remediation/agent.py:143 | live page: F-101 waited; developer approve was refused, lead approve worked
- "The run pauses, and high or critical findings need the security lead." | src/remediation/agent.py:143 | same run; pytest test_high_finding_waits_and_only_a_lead_can_approve
- "A flagged finding detail stays out of the search query." | src/remediation/agent.py:91 | read _retrieve; live page F-106 flagged and waiting
- "It checks six measures over 18 labelled questions and the findings." | src/remediation/evals.py:10 | python -m remediation.evals: six PASS lines
- "Data: twelve guidance documents, two of them restricted, and seven findings." | src/remediation/data.py:8 | listed corpus: HG-01 to HG-10, SEC-01, SEC-02

## Not run

- The Dockerfile was not built. Run it was done with Python 3.13, not 3.11.
- No external model was configured; the model path was read, not run.

## Pictures

- Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

- None.
