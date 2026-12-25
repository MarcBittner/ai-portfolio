# Claims

- "Code checks a proposed row before you can accept it." | src/rulebricks_demo/ask.py:223 | local app: 12% over $500 rejected naming rows 5 and 6, over $1,000 accepted
- "A model is used only when you tick the box." | src/rulebricks_demo/api.py:215 | local app: parser shown as rules engine; with use_model and no gateway an error message came back
- "Conditions run without `eval`." | src/rulebricks_demo/engine.py:48 | read _build and compile_expr
- "Publishing needs passing cases and a table check." | src/rulebricks_demo/api.py:179 | local app: publish blocked on the changed row, then accepted after Accept new outcome
- "publishing is refused when the check reports an overlap or a gap" | src/rulebricks_demo/api.py:179 | read publish and edit_row
- "Eight saved cases, the publish button, and the address of the published version" | src/rulebricks_demo/seed.py:73 | local app: All 8 cases passed
- "At most 400 sessions are kept." | src/rulebricks_demo/seed.py:153 | read Store
- "The list shows at most 100 changes, largest first." | src/rulebricks_demo/engine.py:241 | local app: top 100 shown of 872
- "send no session id, so they reach a shared session" | web/src/snippets.ts:7 | curl without x-session: 409, v4 is a draft
- "Asking for more than 50 currently ends in a server error" | src/rulebricks_demo/api.py:224 | POST /api/ask with 60%: 500
- "Asking the Ask box for 51 or more currently ends in a server error instead of a message." | src/rulebricks_demo/api.py:221 | POST /api/ask with 60%: 500; the reader tried 51%: 500

## Not run

- No live address exists. The five steps were run on a local server with a built page. A model gateway was not run.

## Pictures

- Pending: added by script from a local run.

## Unsure

- Nothing left unproved.
