# alert-rule-migration-desk

Moving alert correlation rules to a new platform is risky for a quiet reason: a rule can convert without any error and still drop alerts, swallow unrelated ones, or merge two incidents into one. This desk replays alert history through the old rules and the new ones, shows every difference, lets a model propose the repair, and holds the cutover until the replay agrees.

**Live:** https://alert-rule-migration-desk.demo.tanglement.ai (synthetic data only)

## Try it (about 3 minutes)

1. Open the page. Both cutover waves say HOLD. Rule R1 is selected: the converted rule misses an upper-case database host and picks up two cache hosts that only look like databases.
2. Press **Try an over-broad suggestion**. It is rejected because replay shows alerts that do not belong. A plain rule-based repair is offered instead.
3. Press **Propose a fix**. A small shared model writes a regular expression. It is accepted only if the replay agrees, and the page says whether the model or the fallback produced it. Press **Approve this fix**.
4. Repeat for R2 and R3 until wave 1 says GO. R4 and R5 each need two fixes: one for matching, one for the field they group on.
5. Read the ticket preview and the customer status update at the bottom. Both are built from the replay results.

## Why it is built this way

- **Replay is the judge.** The model never decides whether its own answer is right. The old rules' incidents are the expected result.
- **A person approves.** Nothing changes until someone presses approve, and the server checks the pattern again on every request.
- **Model text is limited to one regular expression.** Patterns that are too long, invalid, or able to hang the pipeline are refused.
- **Cutover goes in waves.** A later wave waits for the earlier one, and each blocker names an owner.

## Technical details

- FastAPI and one static page. No database: approved fixes are held by the browser.
- `engine.py` holds the old rule semantics (case-insensitive, globs over the whole value), the literal converter, the new policy operators (`EQUALS`, `IN`, `CONTAINS`, `REGEX`) and the replay comparison.
- `suggest.py` builds the prompt from the missed and wrongly added alerts, then scores the reply by replay. If no model answers or the reply fails, a repair derived from the old rule's semantics is used and labelled.
- The model is reached through `LLM_GATEWAY_URL` (an OpenAI-style endpoint). Without it the app runs fully on the fallback.

```
./run.sh setup
./run.sh test
./run.sh serve   # http://127.0.0.1:8047
```
