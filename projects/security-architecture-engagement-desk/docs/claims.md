# Claims

- "Rules decide, and no model is called." | src/sead/engine.py:33 | read engine.py and pipeline.py: no outbound call; register built from catalogue facts
- "Most threats depend on facts declared about each application, such as internet access." | src/sead/catalogue.py:83 | read THREATS "when" rules; campaign site has no login or database threats
- "Two apply to all six." | src/sead/catalogue.py:91 | TH-05 and TH-09 have "when" true for any application
- "The main score is likelihood times impact." | src/sead/engine.py:37 | live register showed 4x5=20
- "Closing a risk needs a written note." | src/sead/engine.py:105 | live demo: Close with evidence with an empty box was refused
- "The server refuses a note shorter than 10 characters." | src/sead/engine.py:105 | live demo refusal text; ten letters "aaaaaaaaaa" were accepted
- "The limit: it does not read the note or check the evidence." | src/sead/engine.py:105 | note "aaaaaaaaaa" closed a risk
- "Accepting a High risk needs an outside approver." | src/sead/engine.py:111 | "digital channels" refused on a High row
- "To accept a High or Critical risk, the approver box must name someone other than the owning team." | src/sead/engine.py:107 | empty approver and owning team refused
- "The limit: it is free text, so "Digital channels team" passes." | src/sead/engine.py:111 | POST /api/status with that approver returned no error
- "Accepted risks stay in the exposure score." | src/sead/engine.py:140 | accepted all 29 gaps: exposure 469 at start, 469 now
- "Accepting does not lower the score." | src/sead/engine.py:140 | same run
- "The limit: the Red, Amber or Green colour counts only open risks, so accepting them all turns it Green." | src/sead/engine.py:138 | accepted all gaps with approver "x": Overall Green
- "The pipeline review reads the file and does not run it." | src/sead/pipeline.py:20 | yaml.safe_load and string checks only
- "The limit: a shell step with "echo trivy" counts as scanning." | src/sead/pipeline.py:62 | workflow with run "echo trivy" returned PASS
- "A colour, the open gaps by rating and up to three next actions appear." | src/sead/engine.py:141 | live demo Update status showed three Next lines
- "Ranks the six applications by the summed score of gaps in the starting register" | src/sead/engine.py:68 | portfolio order printed: 156, 120, 95, 92, 6, 0
- "Two controls have no CCM reference." | src/sead/catalogue.py:64 | counted "ccm": "-" in CONTROLS: mobile_storage and secrets_vault

## Not run
- `uvicorn sead.api:app --port 8080` was not started; the app was driven with the test client locally and the Try it steps on the live demo.
- pytest ran on Python 3.13, not 3.11 (18 passed).

## Pictures
- pending (a script adds them later)

## Unsure
- none
