# Claims

- "The model reads four details and code writes the files." | src/baseplate/scaffold.py:62 | read the prompt and generate(); stub model answered four keys and the files came from templates
- "The details are name, language, database use and web access." | src/baseplate/scaffold.py:62 | read ServiceSpec and _SYSTEM; the four show in the routing line
- "The name and language are cleaned." | src/baseplate/scaffold.py:44 | POST /scaffold name "My Svc!! <x>" language "rust" gave my-svc-x, python
- "The name is cut to 40 lower-case letters, digits and hyphens." | src/baseplate/scaffold.py:55 | POST /scaffold with a name of spaces, marks and brackets; _slug read
- "The limit: in a model reply the two yes or no details are not type-checked, so the text "false" counts as yes." | src/baseplate/scaffold.py:168 | stub model and client_spec sent needs_db "false": result needs_db true
- "The same details give the same files." | src/baseplate/scaffold.py:192 | two identical requests gave equal file sets
- "The limit: with a server-side model the zip can differ from the screen." | src/baseplate/api.py:110 | stub model: screen svc-1, zip svc-2-scaffold.zip
- "It works with no model." | src/baseplate/llm.py:371 | local run with no keys: POST /scaffold, ./run.sh demo
- "The limit: it can misread." | src/baseplate/scaffold.py:118 | offline parse of the sentence below gave needs_db true
- ""does not use any database" is read as needing one." | src/baseplate/scaffold.py:118 | offline parse of "A service that does not use any database" gave needs_db true
- "Of the 8 sample price records, 5 pass, which is below the 98% target." | src/baseplate/ingest.py:27 | live demo Run the data-quality check: 8 checked, 5 passed, 62.5%
- "Open **Diagnostics** and press **Compare modes** to run one description in five modes." | src/baseplate/static/index.html:1089 | pressed on the live demo: rows auto, paid, free, offline, local
- "In the sample file it catches a missing payer, a rate that is not a number, a negative rate and an unknown code type." | src/baseplate/ingest.py:27 | live data-quality check listed those four defects
- "Lists the services on record, including generated ones you add" | src/baseplate/catalog.py:26 | live catalog showed rate-ingest, baseplate and the added ones
- "Shows four targets and checks a sample price file" | src/baseplate/slo.py:32 | live Service health table had four rows

## Not run
- `./run.sh setup`, `test`, `demo` and `serve` were run with Python 3.13, not 3.11. `test` gave 67 passed, 9 skipped.
- The local row of Compare modes: Ollama is not available here. On the live demo it reported no host Ollama; the other four modes ran.
- The Terraform, Kubernetes, Argo CD and CI files were not applied or run.
- No run against Anthropic, OpenAI, OpenRouter or Ollama. A stub gateway was used locally.

## Pictures
- pending (a script adds them later)

## Unsure
- none
