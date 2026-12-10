# partner-onboarding-as-config

**Live:** https://partner-onboarding-as-config.demo.tanglement.ai

A pet benefits program that sells through employers gets a member file from every benefits administrator, and each one is different: its own file format, its own renewal cadence, its own group structure, its own rules about who can buy what. If each new administrator is a new build, growth is limited by engineering time.

Here a partner is one YAML file. One engine reads it, loads the partner's file, decides eligibility member by member and names the reason for every "no". A model drafts the YAML for a new partner, code checks what it proposed, and a gate controls who may change the prompt that does the drafting. All companies, members and pets are invented.

![The page after loading a partner file](docs/screenshot.png)

## Try it (about three minutes)

1. The page opens on **Northfield** already loaded: seven members, one rejected for an impossible hire date, and eligibility per product.
2. Click **Harbor** and **Bluepeak**. A pipe-delimited file with divisions and monthly renewal, then nested JSON with a July renewal. No code differs between them.
3. In Harbor's config change `exclude_states: [WA]` to `exclude_states: []` and press **Run file through config**. The Washington member becomes eligible. Misspell a rule and the config is refused with the exact path.
4. In section 2 press **Promote v3**. It is refused: it reads the enrollment date as the hire date, which would change who is eligible. Press **Promote v2** with approver `lee`: it passes and is written to the decision log.
5. Click **Cedar** (a new partner) and press **Draft a config from this file**. Each field shows whether the model or the rules decided it. Run it, then **Activate partner**.

## Why it is built this way

- **Differences are data.** File format, columns, value translations, group levels, renewal cadence and eligibility rules are all configuration. A new kind of rule is a code change once, then available to every partner.
- **Unknown keys are errors.** A typo in an eligibility rule must not silently mean "no rule".
- **The model drafts, code decides.** A proposed column is kept only if it exists, is not used twice, and its values look like the field. Business terms are never inferred from the file. Eligibility is plain code.
- **A prompt is a release.** It has a version and an author. It replaces the live one only if it is no worse on any labelled file, makes no mistake on an eligibility field, and a second person approves.
- **Leaving a field blank beats guessing.** The gate counts wrong and blank separately, because only a wrong mapping changes who gets covered.

What it deliberately does not do: no per-partner plugins or custom code hooks. Once those exist, onboarding is an application build again.

## Run it locally

```bash
cd projects/partner-onboarding-as-config
pip install -e ".[dev]" gunicorn
pytest -q
PYTHONPATH=src gunicorn partnercfg.wsgi --bind 127.0.0.1:8080
```

## Technical details

- Python 3.11, Django 5 with no database; one static page. Promotion state is in memory per visitor.
- `engine.py` config validation, file parsing (CSV with any delimiter, nested JSON), renewal dates, eligibility. `mapping.py` prompt versions, value checks, scoring and the promotion gate. `data/partners/*.yaml` the three partner configs, `data/prompts.yaml` the versions, `data/labelled.yaml` four labelled file layouts.
- Model calls go through a shared OpenAI-compatible gateway (`LLM_GATEWAY_URL`). Without it, or when it is busy, the live version's rules draft the config and the page says so.
- The gate scores each version's deterministic strategy (header hints and value checks), so results are reproducible. It does not score live model output; doing that would mean running each prompt several times per file and gating on the worst run.
- The cost column is an estimate: prompt length divided by four for tokens, at an assumed price per million, shown on the page.
