# support-answer-replay

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://support-answer-replay-demo.tanglement.dev

![main screen](docs/screenshot.png)

A support team keeps thousands of written how-to answers, and the app they describe changes every few weeks. Some answers become wrong, and nobody knows which. This demo carries out every answer on a map of the new build and shows where each one really ends. It drafts new steps, a person approves them, and AI assistants get only answers that work on the customer's exact build. The phone company, its app and its customers are invented.

## Try it

**3-minute tour** walks the whole path. By hand:

1. Press **Reset sample data**, then **Replay 24 answers on build 8.4**. Two answers are under **Does something else**, although every control they name is still in the app.
2. Open **Lost phone: stop all calls and texts**. The phone follows the old steps and ends on "Mobile data paused". The goal line says the line was not suspended. Press **Find a route that works**: the new steps go through **Security** and **Suspend service**.
3. Press **Publish build 8.4.1**, open the same answer, and press **Approve**. It is refused, because the steps were checked on 8.4.0. Press **Replay and draft again**, then **Approve**.
4. Open **Ask as an assistant**, choose **App build** 8.4.1 and press **Send**. The question about a stolen phone gets the approved steps with their evidence. Choose 8.4.0 and send again: no verified answer for this build, and a new line under **Gaps**.
5. Type "I want my voicemails as text" and press **Send**. One question comes back: which plan is this customer on? Press **monthly** for the steps. Send it again and press **prepaid** for an honest no.

## Why it is built this way

- **The checker has no model and no agent.** Whether steps reach a goal on a map has an exact answer, and it must be the same answer twice. Comparing words is not enough: on the sample library it passes 7 of the 10 answers that need attention.
- **The search is not trusted.** One piece of code finds a new route. Separate code then carries out the finished text and checks the goal and every side effect. A route that changes anything outside the answer's own list is refused, even when it is shorter.
- **An approval belongs to one build and one text.** The waiting repair keeps a hash of both. If either changed, the approval is refused and the repair stays open to be checked again. An assistant has no way to approve.
- **No answer is a normal reply.** If the best match is broken on this build, the next one in the list is not served in its place.

## Technical details

- Python 3.11, FastAPI, Pydantic, SQLite with FTS5. React and TypeScript with Vite. One container; data resets on restart and visitors share it.
- LangGraph runs the two flows that wait for a person: approving a repair, and a follow-up question to the customer. Their place is saved in a SQLite checkpoint file.
- The official MCP Python SDK serves `get_verified_steps` and `list_builds` at `/mcp` (streamable HTTP). The page uses the same tool. Set `PUBLIC_HOSTS` to the address it runs behind, or the SDK refuses the request.
- Questions are matched by text search (BM25), plus answers that share a goal or a screen in the map. It matches words, not meaning. An embedding index is the next step and would add its hits in `candidates` in `src/answer_replay/serve.py`.
- Measured with 30 invented questions the search was not adjusted on: 3 wrong, 5 declined, 4 asked first, 18 right. Rerun it under **Test questions** or with `answer-replay eval`. The sample questions and answers have one author, so real customers would do worse.
- With `LLM_GATEWAY_URL` set, a model may pick one of the top five answers and word a repair. Code rejects any other id and any wording that drops, adds or reorders a control. Without it, templates are used.
- Check your own app under **Your own app**, or in a pipeline: `answer-replay check --map new.json --answers answers/ --fail-on wrong-result,not-possible`. It exits with 1 when an answer has a listed verdict for any kind of customer, and with 2 when a file could not be read. The [file formats](src/answer_replay/data/format.md) are short.
- One screen from a real Android phone (`uiautomator dump`) can be compared by name only.
- Tests: hand-written verdicts for all answers on two builds, random maps where search and replay check each other, stale and simultaneous approvals, a restart while a repair waits, the real MCP client over HTTP, cut-off Android files, and rejected model output.
- Not included: sign-in, separate customers' data, exploring an app to draw its map, embedding search. The maps here are drawn by hand, and a verdict is only as right as the map. [Questions and answers](docs/QUESTIONS.md) has more.

```sh
docker build -t support-answer-replay . && docker run -p 8080:8080 support-answer-replay
```
