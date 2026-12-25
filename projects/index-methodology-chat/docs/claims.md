# Claims

- "The model proposes a change and code applies it." | src/index_chat/agent.py:145 | stub reply with cap_pct 90 and themes grid, crypto: crypto rejected, cap set to 50, both listed
- "Some requests are refused before the model." | src/index_chat/agent.py:28 | "4. Hindsight" and "top performing grid names" refused; "Keep the stocks that rose the most" was not; test_hindsight_and_injection_are_refused_before_the_model
- "Keyword rules stand in for the model." | src/index_chat/agent.py:214 | no gateway, stub "nope" and stub "[1]" gave keyword rules; a stub server answering {"error":"odd"} gave HTTP 500
- "Step 3 drops companies under 5 billion dollars." | src/index_chat/agent.py:90 | pressed 3. Widen: min_mcap_b 0 to 5, theme cooling added
- "Six numbered rules written from the stored settings" | src/index_chat/methodology.py:140 | read rulebook on screen: six lines
- "Index level by month after a one-year warm-up, with figures compared to the previous version" | src/index_chat/backtest.py:8 | months 12 to 59 of 60; change column seen for version 2
- "It returns as version 4 with the same fingerprint." | src/index_chat/api.py:107 | pressed Restore on version 1: version 4, fingerprint 500ed8dfd17a equal to version 1
- "starts at 1000 after a 12-month warm-up." | src/index_chat/backtest.py:8 | read START_MONTH and BASE
- "27 invented companies in 10 themes with 60 months of seeded prices." | src/index_chat/data.py:31 | counted UNIVERSE and themes; MONTHS = 60
- "sessions are kept in memory, up to 500 with 30 versions each, and are lost on restart." | src/index_chat/api.py:15 | read MAX_SESSIONS and MAX_VERSIONS
- "When a model is set, messages that pass the refusal patterns go to it with the current rules and an IP address." | src/index_chat/llm.py:26 | stub server received x-visitor-id 203.0.113.9, the forwarded address sent to the app
- "a company limit the model gives as the number 90 becomes 50, with a note." | src/index_chat/methodology.py:50 | stub cap_pct 90 became 50 with a note

## Not run

- The live address: this session's network refuses it, so the Try it steps were done in Chromium on a local copy. `scripts/not-live-demos.txt` lists this project as taken down on 2026-12-20, so the address may not answer.
- With a real model: none was available. A stub stood in for it.

## Pictures

- `main.webp` is the picture already in docs/. `after.webp` is pending.

## Unsure

- That the live address serves this code.
