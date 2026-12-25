# Claims checked against the code

- "A draft is replaced by the code's text when a digit number in it, read without its sign, is close to none of them." | src/readout/assistant.py:75 | tests/test_api.py stub "9.87"
- "A match can be off by 3 percent or 0.06, whichever is more, or by a factor of a thousand." | src/readout/assistant.py:75 | local call of unsupported()
- "Fixed phrase patterns catch some mix drafts that move money the wrong way, and some regional drafts that urge more spend when the test shows no payback." | src/readout/assistant.py:163 | code read and tests
- "The regional test computes a 95 percent range and the mix model a 90 percent range." | src/readout/geo.py:72 | code read; percentiles 5 and 95 in mmm.py

## Numbers
- "Section 1 shows a streaming video test: a lift of 3.9% and a return of 1.64 per dollar, against the platform's claim of 3.1." | src/readout/geo.py:13 | local page walk
- "The platform claims 6.4 per dollar and the test finds no lift." | src/readout/geo.py:17 | local page walk
- "The page's p value shuffles the labels 2000 times, the eval's 400." | src/readout/geo.py:72 | code read
- "**Mix model:** carry over and saturation per channel are chosen on a 13 week holdout." | src/readout/mmm.py:1 | code read

## Not run
- `pip install -e '.[dev]'` was not run as written; packages were installed with uv into a venv, then `pytest -q` (21 passed) and `uvicorn` were run.
- No model endpoint was configured.
- There is no live address; Try it was walked on a local server.

## Pictures
pending

## Unsure
none
