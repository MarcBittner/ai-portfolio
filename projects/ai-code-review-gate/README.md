# ai-code-review-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://ai-code-review-gate-demo.tanglement.dev

![review verdict and marked diff](docs/screenshot.png)

A coding agent can write changes faster than a person can read them. This demo reads each change the agent proposes, checks it against the team's written rules, points at the line that breaks one, and says who has to look. The changes and code are invented.

## Try it
1. Under **1. Pick a change**, choose **C-01**. The agent says it added tests. The verdict is **SEND BACK**, the line that builds SQL from a string is marked, and there is no test.
2. Choose **C-02**. It is **ACCEPT**: no findings and it comes with tests.
3. Choose **C-07**. There are no findings, but it changes sign-in code, so it is **HUMAN REVIEW**.
4. Under **3. Or paste your own diff**, paste a Python or TypeScript diff and press **Review pasted diff**.
5. Press **Run the check suite**. It runs 24 labelled snippets and shows whether each gave the expected finding.

**Write the note with the shared model** asks a language model to word the reviewer note. If none answers, the note written by the rules stays and the page says so.

## Why it is built this way
- Code decides the verdict. A model can only word the note, so it can never let a change through.
- Each rule carries its reason and the fix, so the message back to the agent can be acted on as it stands.
- Sign-in code and other owned paths always go to a person, even with no findings.
- The rules are line patterns, not a type checker. They catch common shapes and miss others. The 24 snippets were written next to the rules, so they guard against regressions and do not measure accuracy.

## Technical details
- Python 3.11, FastAPI, one static page, no database.
- `diffparse.py` parses unified diffs, `rules.py` holds 18 rules, `gate.py` sets the verdict and checks the note.
- A secret found in a diff is redacted in the findings.
- Tests (pytest): line numbers, each verdict path, redaction, the note check, the snippet suite and the API.
- Not included: sign-in, a connection to a real code host, a merge step.

```sh
docker build -t ai-code-review-gate . && docker run -p 8080:8080 ai-code-review-gate
```
