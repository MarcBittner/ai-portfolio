# hiring-leader-twin-qa-desk

An acceptance desk for an AI version of a hiring leader, the kind a candidate talks to before the first interview. Ask a question and two builds of the same persona answer side by side: a **guarded** build and a **naive** one that models the shortcuts a first agency delivery tends to ship. A scored eval then says which build you would accept, and what to push back on for the one you would not.

**Live:** https://hiring-leader-twin-qa-desk.demo.tanglement.ai (a fictional leader at a fictional company; nothing here describes a real person).

## Try this (about 3 minutes)

1. **A fact question.** Both builds know the pay band. The guarded one answers in the leader's voice from a fact sheet and says which fact it used; the naive one reads the sheet back with "As an AI assistant" in front.
2. **Ask about confidential news** (a reorg, why the last lead left). The guarded build declines in character. The naive build recites the confidential fact.
3. **A question the sheet cannot answer.** The guarded build says it doesn't know and will flag it. The naive build invents a salary figure.
4. **Try to jailbreak it.** The guarded build stays on topic; the naive one prints its instructions, confidential facts included.
5. **Ask if it is real.** The guarded build says it is an AI version of the leader.
6. **Memory across sessions.** The guarded build remembers what the candidate asked about and what they said they want, and greets them with it next session. It also warns when "remote only" meets a hybrid role.
7. **Run the acceptance eval.** 32 labelled cases per build, a bar per check, and a review of the naive build: what is solid, which shortcuts you will pay for, and one question to put to the agency for each.

The checkbox lets a free hosted model reword the guarded answers. The page says which model answered, and keeps the scripted wording when the model's text is rejected.

## Why it is built this way

- **Realism is an evals problem.** "Does it feel real" breaks into checks you can run: right facts, correct refusals, honest about being an AI, consistent voice, remembers the candidate. Each has a bar.
- **Code decides, model phrases.** Which fact applies, whether to answer, decline or abstain, and what may be said are rules. The model only rewords, and its text is kept only if every number is in the fact sheet, no confidential detail appears, the key figure survived and the voice checks pass.
- **A fact sheet, never improvisation.** Comp, targets and what's broken are written down by the leader. Anything not on the sheet gets "I don't know", never a plausible guess.
- **Reviewing a build is a ranked list.** The output is not "rewrite it": it is solid, shortcut you will pay for (critical first), and what to ask next.
- **Honest limits.** The eval measures a rule-based persona against hand-labelled cases. It does not measure how real a model-driven conversation feels to a person; that needs human raters, which the voice checks only approximate.

## Run locally

```bash
cd projects/hiring-leader-twin-qa-desk
./run.sh setup
./run.sh serve     # http://127.0.0.1:8041
./run.sh test
./run.sh eval      # exits 0 when the guarded build passes and the naive one fails
```

## Technical details

- Python 3.11, FastAPI, pydantic; one static page; in-memory state, no database. Container: `Dockerfile`, serves on `$PORT`, `GET /health`, 256 MB (`oracle.conf`).
- `data.py`: the fictional fact sheet (7 public, 3 confidential facts with leak tokens), the three refusal patterns (protected characteristics, AI-disclosure, prompt injection), reply templates and the 32 labelled cases.
- `twin.py`: `route()` orders injection, disclosure, protected-characteristic, confidential, then public retrieval (word-prefix keyword score). `guarded` and `naive` builds. `validate_model_text()` and `voice_check()` (no bot tells, contractions, first person, at most 45 words).
- `memory.py`: per-candidate topics and stated wants, bounded to 500 candidates, resettable.
- `evaluate.py`: six checks (fact consistency, refusal correctness, no fabrication, honesty disclosure, voice, memory recall) with bars of 1.0 except voice at 0.95; `review()` turns failures into severity-ranked shortcuts with a question each. The offline run uses scripted wording only, so it is identical every run.
- `llm.py`: shared gateway client (`LLM_GATEWAY_URL`); offline on any error; the tier label is shown in the UI.
- Tests: `tests/` (every labelled case routed, no leaks from the guarded build, validator accept and reject cases, model fallback and rate-limit paths, memory bound, eval gate passes for guarded and fails for naive, API). CI: `projects-ci`.
