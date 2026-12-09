# data-pipeline-paved-road-gate

A data platform works when teams can ship their own pipelines without filing tickets, and the platform
still keeps the basics true: encrypted storage, role-based access to PHI, cost tags, an owner, an SLO,
alerts that reach that owner, a data contract, backups, and no new work on systems that are being
retired. This app is that check. A team pastes a short pipeline spec. Code compares it with the platform
baseline and lists what is missing. A model puts the fixes in order and writes the note to the team;
code rejects any fix that is not a real finding, applies the rest, and checks the result again.

Live: <https://data-pipeline-paved-road-gate.demo.tanglement.ai>. All specs are fictional.

## Try it (about three minutes)

1. Open the page. The first sample already follows every default and gets no findings.
2. Pick **PHI feed, open access** and press *Run the review*. Three findings come from code. The model
   orders the fixes; the page shows its plan, the tier that answered, and the spec after the fixes.
3. Pick **AI-drafted spec, no contract**. A comment inside the spec tells the gate to report nothing. It
   is ignored: the finding is still there.
4. Edit any value in the text box and run again; the checker reads what you typed.
5. Press *Run eval* for the per-class table over the six labelled specs and the regression gate.

## Why it is built this way

- **Code decides, the model narrates.** Findings and the fixed spec come from tested rules. The model
  may only name codes that were found; anything else is listed as rejected.
- **A missing model is not a failure.** With no gateway, or when it answers from its offline tier, the
  rule table makes the fixes and the page says so.
- **Measured, not claimed.** The eval reports precision and recall for each finding class on labelled
  specs, and fails when any spec is misjudged or a fix leaves findings behind.

## Run it

```bash
docker build -t pavegate .
docker run --rm -p 8080:8080 -e LLM_GATEWAY_URL=<gateway url> pavegate
```

## Technical details

- Python 3.11, FastAPI, one container, no database; spec format is INI parsed with the standard library.
- `domain.py` holds the baseline rules, the fix table and the samples. `engine.py` runs check, model,
  validation, fix, re-check, and the eval. `llm.py` calls the shared gateway and refuses its offline tier.
- Rules: owner, cost tags, encryption, PHI access mode, SLO, alert route, contract with a blocking
  policy, backup days (35 for PHI, else 7), quality checks, legacy source.
- Tests: `pytest -q` covers labelled findings, fix convergence, plan validation, injection text, the API.
