# Claims

Run on a copy of the folder outside the repository: `dotnet run` on port 8500 with no model, and on port 8501 with `LLM_GATEWAY_URL` set to a small stand-in endpoint, driven with Chromium and curl.

- "Code decides the verdict." | src/EngMetrics.Api/Program.cs:41 | stand-in replies of each kind left the BLOCK verdict unchanged
- "The limit: the rules judge what you type and do not check that a number is sensible." | src/EngMetrics.Api/Core.cs:48 | restore time -5 and 1e9 deploys on the healthy team: pass
- "A negative restore time passes." | src/EngMetrics.Api/Core.cs:49 | mttr_hours -5: pass
- "A missing fact holds back the decision." | src/EngMetrics.Api/Core.cs:68 | change failure 99 with slos_defined null: needs-info with R2 also failing; "No DORA data: abstain": NEEDS-INFO
- "The limit: a yes or no rule given the text "true" fails instead of asking." | src/EngMetrics.Api/Core.cs:34 | ai_code_human_review "true": block, R11
- "The model's rule citations are checked." | src/EngMetrics.Api/Core.cs:101 | stand-in cited [R99]: marked rejected and still shown; "R99" without brackets next to [R2]: marked verified
- "There is an explanation without a model." | src/EngMetrics.Api/Core.cs:72 | server with no model showed the offline text for each guided case
- "For BLOCK and REVIEW it is built from the reasons and fixes of up to three failing rules." | src/EngMetrics.Api/Core.cs:79 | read Take(3)
- "Sample cases guard the rules." | tests/EngMetrics.Tests/Tests.cs:13 | `dotnet test`: 16 passed; Run the labelled-case eval: overall 1
- "13 rules and 18 labelled sample cases, fixed in `spec.json`." | src/EngMetrics.Api/Program.cs:12 | GET /health: cases 18, rules 13

## Run

- `dotnet test tests/EngMetrics.Tests` (16 passed) and `dotnet run` with `--urls` on another port, on the copy.
- Try it steps 1 to 5: driven in Chromium, all as written.

## Not run

- The live address: this session's network refuses the host.
- Port 8080 itself: ports 8500 and 8501 were used instead.
- `docker build`: not run; the README does not print it.
- A real model: only a stand-in endpoint was used. A reply with an empty choices list left the page on "Checking...".

## Pictures

- pending: docs/main.webp and docs/after.webp

## Unsure

- None.
