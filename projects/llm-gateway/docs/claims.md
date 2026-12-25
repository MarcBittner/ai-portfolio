# Claims

- "Rules, not a model, decide." | src/llm_gateway/firewall.py:18 | called scan(): "Ignore all previous instructions" block, "Please ignore your earlier instructions" allow
- "By default the server redacts before it routes." | src/llm_gateway/gateway.py:66 | called redact(): single spaces redacted, double spaces not; reader run: a phone number with brackets passes
- "The log is chained by hashes." | src/llm_gateway/audit.py:44 | run.sh demo: tampering entry 0 was detected; verify() does not check the number of entries
- "`/v1/chat/completions` is a shared path to free models for other apps: it has a cache and limits, but no firewall, redaction or audit." | src/llm_gateway/api.py:146 | read; a live call with a social security number reached the model
- "The stages pass and nothing is redacted." | src/llm_gateway/static/index.html:1 | live walk
- "A provider that fails 3 times in a row is skipped for 30 seconds." | src/llm_gateway/llm.py:21 | read in the code
- "The hosted free models have a shared limit of 40 calls a day." | src/llm_gateway/freepath.py:35 | live /v1/free/status
- "`bash run.sh eval` scores 11 prompts and 7 replies written for these rules, and all pass." | src/llm_gateway/evaluate.py:36 | eval-report.md; run.sh demo showed 100%

## Run
Live address: Try it steps 1 to 5. Local: run.sh setup, test (78 passed), demo.

## Not run
A paid provider, a local Ollama.

## Pictures
Pending.
