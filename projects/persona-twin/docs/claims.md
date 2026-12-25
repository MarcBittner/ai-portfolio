# Claims

- "**A twin searches its own documents.**" | src/persona_twin/persona/twin.py:79 | POST /ask with debug for a new twin: retrieved passages all from that twin
- "Both searches, by meaning vector and by keyword, are filtered to the chosen twin." | src/persona_twin/persona/twin.py:79 | read ask_twin: persona_id passed to store.search and bm25.search
- "The limit: a fact outside the passages it picks can be missed." | src/persona_twin/persona/twin.py:90 | read: reranked[:k], k is 5 by default
- "**A listed source was really retrieved.**" | src/persona_twin/persona/twin.py:105 | read: valid_ids filter; tests/test_api.py and test_chat.py pass
- "A cited passage id that was not in the retrieved set is dropped." | src/persona_twin/persona/twin.py:105 | same
- "The limit: nothing checks that the passage supports the answer." | src/persona_twin/persona/twin.py:105 | read: only the id is checked
- "The limit: nothing checks that the passage supports the answer, and with the gateway code may pick the source itself." | src/persona_twin/llm/gateway_llm.py:50 | read _wrap_structured
- "**Documents are redacted before they are stored.**" | src/persona_twin/api/app.py:344 | POST /personas with an email in a document: stored file holds [EMAIL_1]
- "Document names, the twin's name, tagline, bio and voice notes are not redacted." | src/persona_twin/api/app.py:345 | POST /personas kept tagline 415-555-0100 and bio email; Redactor kept 4155550100
- "**Offline, the stand-in judges by shared words.**" | src/persona_twin/llm/mock.py:55 | POST /ask offline "cryptocurrency exchange": refused
- "It works from word overlap, not meaning." | src/persona_twin/llm/mock.py:55 | read the stand-in
- "The limit: shared words are not proof, so "How many tomato seedlings did you repot on Mars?" gets the garden notes back." | src/persona_twin/llm/mock.py:55 | POST /ask with that question: answered from the garden journal
- "| Interview | One twin asks another questions |" | src/persona_twin/api/app.py:737 | tests/test_interview.py

- "Open **build** and paste "Mail jo@example.com or call 415-555-0100." into a document box." | frontend/app/routes/builder.tsx:74 | live demo: the preview showed 1 email and 1 phone
- "Needs Bash, Python 3.11 or later and Node.js 20 or later with npm." | run.sh:93 | ran setup and frontend-build with Node 22; react-router packages declare Node 20 or later

## Not run

- A twin was not created on the live demo (step 4 stops at the preview); creation was run locally.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

None.
