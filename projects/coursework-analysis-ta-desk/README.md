# coursework-analysis-ta-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://coursework-analysis-ta-desk-demo.tanglement.dev

![A student's work with the source document, two flags and the rubric](docs/screenshot.png)

A teaching assistant on applied AI college courses has to grade fairly, answer quickly and teach students to check what an AI tool wrote for them. This desk reads a student's work next to the source document, flags invented figures and copied personal data, shows which sentence earned each rubric point, checks the feedback before it goes out, and lists who has fallen behind. All students and documents are invented. The page may take a moment to wake.

## Try it
1. The page opens on **Student F**. Under **2. Flags to look at first** you see figures that are not in the source document and customer contact details copied into the report.
2. In **3. Rubric, with evidence**, each criterion shows the student's own sentence and suggested points.
3. In **5. Feedback to the student**, add the line `Obviously "the robot does it all".` and press **Check my feedback**. It reports a quote that is not in the work and a word to reword. **Mark ready to release** then says it is not ready. Nothing is sent.
4. Scroll to **6. Your class this week** for each student's score and flag count, hands-on exercises for the discussion section, and a draft message for each student with nothing handed in.
5. In **7. Office hours: analyze any text**, press **Analyze**. You see reading ease, hedged sentences, absolute claims, passive voice, personal data and a copy that is safe to paste into an AI tool.

## Why it is built this way
- The analysis is plain code, so a student can be shown how each number was found.
- The rubric only suggests points and quotes the sentence it matched. The TA decides the grade.
- Feedback is checked by code: quotes must exist in the work, no personal data, no invented figures.
- A language model may only reword the feedback. Its text is used only if it passes the same check, and the screen says which text you are reading.

## Technical details
- Python 3.11, FastAPI, one static page. No database and nothing stored.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the code-written feedback is used.
- Tests: pytest covers scoring, the flags, redaction, the feedback check, the class plan and the fallback without a model.
- Not included: sign-in, uploading your own assignments, sending messages. The rubric matches wording, not meaning.

```sh
pip install -e '.[dev]' && pytest && PYTHONPATH=src uvicorn tadesk.api:app --port 8080
```
