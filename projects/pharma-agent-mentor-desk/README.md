# pharma-agent-mentor-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://pharma-agent-mentor-desk-demo.tanglement.dev

![forum queue with a learner post open](docs/screenshot.png)

A mentor on a part-time AI course for pharma staff has a forum to answer every day and a weekly 1:1 with each learner. This desk puts the most urgent post first, finds what is wrong in the learner's agent code, drafts the reply and prepares the calls. The learners, posts and patient details are invented.

## Try it

1. Press **Reset sample data**, then **Forum queue**. The first post is tagged **Patient data**: a learner pasted patient details into the forum.
2. Press **Draft reply**, then **Post reply**. It is refused. Press **Remove patient details**, then **Draft reply** and **Post reply** again. It posts.
3. Open **Workspace kernel dies and my GPU quota shows zero** and press **Escalate to Mentor Operations**. A handover note appears.
4. Press **1:1 sessions**. Each learner has a UK call time, their local time, their open posts and a suggested deep dive.
5. Press **Check learner code**, then **Check code**. The sample agent has three problems, each with its line number.

## Why it is built this way

- Learner code is parsed, never run. It is safe to check whatever a learner pastes.
- The checks and reply drafts are plain rules, so the same post always gets the same advice and the mentor can see why. The mentor edits every draft before posting.
- The server refuses a reply while the post shows patient details, or if the reply repeats them. A disabled button would not be enough.

## Technical details

- Python 3.11 and FastAPI (`/docs`), code checks built on the standard `ast` module, one static page with no build step.
- State is held in memory, shared by all visitors, and resets on restart.
- Tests: pytest covers each code check, redaction, queue order, the reply rules and the session list.
- Not included: a language model, sign-in, a real forum connection. Patient detail matching knows a few formats only (NHS number, date of birth, titled names) and is not a data loss prevention tool.

```sh
docker build -t pharma-agent-mentor-desk . && docker run -p 8080:8080 pharma-agent-mentor-desk
```
