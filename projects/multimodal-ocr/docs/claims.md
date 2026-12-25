# Claims in the README of multimodal-ocr

- "Patterns outrank the model." | src/multimodal_ocr/llm_ner.py:55 | read the branch; tests/test_security.py passes
- "The model can only point at text that is there." | src/multimodal_ocr/llm_ner.py:32 | POST /process with words "Bob Bob" and client_ner Bob: redacted text "[PERSON] Bob"
- "Card numbers must pass a checksum." | src/multimodal_ocr/detect.py:28 | POST /process with 4111111111111112 and 4111.1111.1111.1111: neither matched
- "It works with no model at all." | src/multimodal_ocr/llm.py:223 | local server with no keys and no Ollama: routing mock, intake sample redacts email, SSN and phone, name stays

- "In one of our runs a small fallback model left it visible." | src/multimodal_ocr/llm_ner.py:21 | walked on the live address 2026-12-24: routing showed qwen2.5-3b-instruct, "Jordan Rivera" stayed in the redacted text

## Not run

- "Choose a document under sample document and press Detect & redact": the same call was run through the API and the three example buttons, not by that button.
- Real image reading (Tesseract) was not run; POST /ocr answered that it is not installed.
- The Run it block was run on a copy, with the virtualenv made by uv because this machine lacks the venv module; setup, demo, test and serve ran.

## Pictures

pending: a script adds docs/main.webp and docs/after.webp later

## Unsure

none
