# Claims checked for bank-agent-release-desk

- "The runtime holds and refuses tool calls, not the prompt." | src/releasedesk/runtime.py:32 | tests/test_desk.py runtime test passed; live demo showed a held payment
- "A tool that was not granted does not run. A granted tool ticked for approval is held instead of run." | src/releasedesk/runtime.py:35 | tests/test_desk.py test_runtime_holds_and_refuses passed
- "Untick approval and the pretend payment can run, though the release checks block that version." | src/releasedesk/runtime.py:35 | POST /api/run with no approval list and wrong_turn: the 4999 credit was executed (posted false, simulated); release of the same change was blocked
- "The tool server at `/mcp/` also answers direct calls with no grant or approval." | src/releasedesk/api.py:118 | tools/call payments.issue_credit posted to /mcp/ returned 200 with a simulated result
- "A release needs a pass rate, not one good run." | src/releasedesk/release.py:54 | live demo: the wire change passed the three written rules and was blocked at 265/300
- "Each test case runs 100 times." | src/releasedesk/release.py:12 | live demo table showed 100 runs per case
- "Over all runs together, the low end of the 95% range must reach 90%, and the rate must not be worse than production's beyond chance." | src/releasedesk/evals.py:24 | live demo details showed the floor 90%; tests passed
- "Deployment files come only with a released change." | src/releasedesk/release.py:110 | live demo: blocked runs showed no files, the released run showed three
- "For a change made on the page, they name a private image registry, limit outgoing traffic and let the agent's role read its own secrets." | src/releasedesk/bundle.py:13 | read; tests checked the registry name in the released files
- "Each decision after the first stores the hash of the one before, so changing an entry without redoing the hashes shows up." | src/releasedesk/release.py:88 | tests/test_desk.py test_edited_audit_entry_is_detected passed
- "The limit: the hash has no key, the record is in memory, and after 200 decisions the old ones are dropped and the check reports a broken chain." | src/releasedesk/api.py:72 | posted 202 releases to a local app: intact true at 200, false at 201
- "Press **Run release checks**. The change is blocked with 4 failed checks, each with its evidence." | src/releasedesk/spec.py:58 | live demo: Blocked: 4 checks failed
- "Tick the **Needs approval** box beside `payments.issue_credit`, set **Model** to the large private one, and press **Run release checks**. It is released, with three deployment files." | src/releasedesk/bundle.py:95 | live demo: Released, three files listed
- "Set **Agent** to \"Wire limit requests\" and press **Run release checks**. The written rules pass, and the test results still block it." | src/releasedesk/spec.py:65 | live demo: Blocked: 2 checks failed
- "The written rules pass, and the test results still block it." | src/releasedesk/release.py:54 | live demo

## Not run

- `uvicorn` with the printed command was not started as a separate server here; the app was exercised through its test client, and the Try it steps on the live demo.
- The command line check was run only by its pytest case.
- Docker was not used.

## Pictures

Pending: docs/main.webp and docs/after.webp are to be added by the picture script.

## Unsure

- Nothing kept.
