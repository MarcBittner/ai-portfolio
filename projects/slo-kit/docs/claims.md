# Claims

Run on a local copy with `./run.sh serve`, a stand-in model gateway on a local port, and a headless browser.

- "It resets the service and runs 300 requests." | src/slo_kit/static/index.html:1189 | pressed Healthy traffic; 300 requests shown, the line in the page script calls Reset then the load
- "The error budget, the share of requests allowed to fail, drops to zero with a burn rate of 40." | src/slo_kit/slo.py:20 | pressed Inject an incident; 0.00% budget left, burn rate 40
- "Code sets the severity, not the model." | src/slo_kit/incident.py:287 | stand-in replied severity "none" during an incident; response stayed `sev1`
- "The limit: the model's summary and steps are not checked against the severity, so they can disagree with it." | src/slo_kit/incident.py:216 | stand-in replied "All is fine" and step "Go home."; both were returned
- "One simulated send feeds both metrics and traces." | src/slo_kit/service.py:60 | read `_simulate`; counts and traces matched after load runs
- "A fresh run repeats itself." | src/slo_kit/service.py:55 | reset and ran the same fault twice; identical SLO output
- "The count is rounded, so at 70% each request fails." | src/slo_kit/service.py:55 | `round(1 / 0.7)` is 1, so the test `_n % 1 == 0` is true for each request (read, not run)
- "The summary works with no key." | src/slo_kit/llm.py:316 | pressed Generate incident summary with no key; offline text. A reply `{"suggested_steps":5}` gave HTTP 500
- "In auto or local mode it sends it the snapshot and posts the summary text back." | src/slo_kit/static/index.html:1013 | read the Ollama bridge in the page script; not run
- "The server does not check what it says." | src/slo_kit/incident.py:265 | posted `client_summary` "Nothing is wrong."; returned as the summary
- "Requests and error rate since the last reset, and p50 and p95 latency over the latest 5,000 requests" | src/slo_kit/metrics.py:14 | read the bounded latency window
- "a load above 5,000 or an error rate above 100% is refused, and the page can still report success" | src/slo_kit/models.py:18 | chose 6000 and 150 in the page; refused, page reported the run

## Not run

- Live address: this session's network does not allow it. All Try it steps were done on a local copy.
- Any real model provider and a browser-side Ollama: none was available.

## Pictures

Pending.

## Unsure

None.
