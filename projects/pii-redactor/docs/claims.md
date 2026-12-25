# Claims

- "Structured details are found without a model." | src/pii_redactor/detect.py:115 | `./run.sh --no-venv demo`: email, SSN and card tokenised offline
- "Patterns match them, and card numbers, IBANs and IP addresses are also validated." | src/pii_redactor/detect.py:100 | Python: a card failing the checksum passed through
- "A pattern match wins over a model match." | src/pii_redactor/llm_ner.py:48 | read the code; tests
- "A model's item must appear in the text." | src/pii_redactor/llm_ner.py:40 | read the code
- "The limit: each wording the model returns is located once, so a repeated name can stay in the output." | src/pii_redactor/llm_ner.py:40 | live page: "Jane Doe called. Jane Doe wants a refund." left the second name
- "The rewriting itself uses no model." | src/pii_redactor/redact.py:70 | read the code
- "`POST /detect` and `POST /redact` take up to 100000 characters." | src/pii_redactor/models.py:5 | read the model
- "| EMAIL | 48 | 0 | 0 | 1.000 | 1.000 | 1.000 |" | bench/bench.py:1 | `PYTHONPATH=src python bench/bench.py` printed the same row
- "| IBAN | 44 | 0 | 0 | 1.000 | 1.000 | 1.000 |" | bench/bench.py:1 | `PYTHONPATH=src python bench/bench.py` printed the same row
- "| SSN | 47 | 0 | 0 | 1.000 | 1.000 | 1.000 |" | bench/bench.py:1 | `PYTHONPATH=src python bench/bench.py` printed the same row
- "| CREDIT_CARD | 44 | 1 | 0 | 0.978 | 1.000 | 0.989 |" | bench/bench.py:1 | `PYTHONPATH=src python bench/bench.py` printed the same row
- "| PHONE | 46 | 0 | 12 | 1.000 | 0.793 | 0.885 |" | bench/bench.py:1 | `PYTHONPATH=src python bench/bench.py` printed the same row
- "| IP_ADDRESS | 44 | 0 | 0 | 1.000 | 1.000 | 1.000 |" | bench/bench.py:1 | `PYTHONPATH=src python bench/bench.py` printed the same row
- "| STREET_ADDRESS | 43 | 0 | 10 | 1.000 | 0.811 | 0.896 |" | bench/bench.py:1 | `PYTHONPATH=src python bench/bench.py` printed the same row
- "| **micro-avg** | 316 | 1 | 22 | 0.997 | 0.935 | 0.965 |" | bench/bench.py:1 | `PYTHONPATH=src python bench/bench.py` printed the same row

## Not run

- `./run.sh setup`, `test`, `serve` as written: they create a virtualenv in the folder. The tests were run with pytest and the demo with `--no-venv`.
- Docker image and deploy manifests: not built.

## Pictures

- pending

## Unsure

- none
