# ai-tool-lesson-studio

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://ai-tool-lesson-studio-demo.tanglement.dev

![test results and the lesson built from them](docs/screenshot.png)

For people who teach others to use AI tools. A lesson is only worth something if someone tested the tool first. This studio runs a tool on everyday work (meeting notes, a customer reply, a release note), checks each answer, and writes a lesson, a newsletter item and a short video script from that record. All inputs are invented.

## Try it
1. Leave **Turn meeting notes into action items** selected and press **Load all sample outputs**. The three answers fill in, marked as hand-written samples.
2. Press **Build lesson from these results**. You see 5 of 7 checks passed. One sample made up a due date, and both of its failures appear under **Where it broke**.
3. Under the newsletter item, press **Add a hype sentence**, then **Check claims**. It flags "never" and "saves": three inputs cannot show the first, and time saved was not measured.
4. Press **Run live model** on one input. The answer is replaced by a real model's answer, and the source line names the model. This can take half a minute.

## Why it is built this way
- Pass or fail is decided by code, not by a model grading itself, so a reader can see why.
- Every piece states how many inputs were tested and where each answer came from: live model, sample or pasted.
- The claim check only flags what the test record cannot support. It does not certify that the rest is true.

## Technical details
- Python 3.11, FastAPI, one static HTML page. `data.py` holds the tasks and checks, `engine.py` scores and writes, `llm.py` calls the model.
- Stateless: nothing you paste is stored.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. The image has a default; if it cannot be reached, use samples or paste.
- Tests: pytest covers the checks, the made-up date, the scope line in the lesson and the claim checker.
- Not included: accounts, saved lessons, publishing, or testing tools that need files or images.

```sh
docker build -t ai-tool-lesson-studio . && docker run -p 8080:8080 ai-tool-lesson-studio
```
