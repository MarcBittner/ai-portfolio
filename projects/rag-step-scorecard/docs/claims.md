# Claims checked for README.md

- "All five steps fail, starting with the first." | src/rag_steps/pipeline.py:196 | Clicked q28 on localhost: five FAIL rows
- "Cost per 1,000 runs drops to $0.138 from $1.956, and the gate shows BLOCKED with each step that got worse." | src/rag_steps/scorecard.py:62 | Pressed v2-cheap on localhost
- "This app scores five steps over 30 labelled questions about operations runbooks, and blocks a version when a step's pass rate drops by more than 5 points." | src/rag_steps/scorecard.py:62 | rag-gate for v2-cheap and v3-tuned
- "- **A score for each step.**" | src/rag_steps/scorecard.py:36 | Read the code; table on localhost
- "- **Code decides pass or fail.**" | src/rag_steps/pipeline.py:124 | Read the five checks
- "The answer rule looks for the expected words, so a wrong answer that contains them passes." | src/rag_steps/pipeline.py:175 | Read the code: substring test
- "- **One gate, on the page and as a command.**" | src/rag_steps/scorecard.py:62 | rag-gate exit 1 and 0
- "It blocks a step pass rate drop of more than 5 points, or end-to-end p95 or cost up by more than 20%." | src/rag_steps/scorecard.py:10 | Read the code
- "- **The scorecard repeats exactly.**" | src/rag_steps/pipeline.py:81 | Tests passed; read the code
- "- **The live call stays out of the score.**" | src/rag_steps/api.py:60 | Read the code
- "It shows one answer from a real model and changes no number." | src/rag_steps/api.py:60 | Read the code: live() only returns the reply
- "A reply with null content makes the request fail." | src/rag_steps/llm.py:32 | Fake gateway sent content null: HTTP 500

## Not run

- Try it on the live address: this session's network refuses it. The steps were run on localhost, the live button with no gateway, and the API with a fake gateway.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

None.
