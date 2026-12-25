# Field Vault

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://field-vault.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams that analyse medical claims should not see who the patient is unless their job needs it.
This demo hides names behind stand-in codes, checks role and purpose before a field request shows a name, and
keeps a log that shows when an entry was changed.

**Live demo: [field-vault.demo.tanglement.ai](https://field-vault.demo.tanglement.ai)**

The members, providers and claims are invented. Do not paste real patient data.

![The field vault page with its access console and de-identified records](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/field-vault/docs/main.webp)

## Try it

1. Press **Analyst reads a code**. The diagnosis code comes back, with an audit number.
2. Press **Analyst re-identifies (denied)**, then **Care coordinator, treatment**. The analyst is refused the member's name. The coordinator gets it.
3. Press **Detect & redact** on the sample note. With no model, the name, birth date, visit date, phone and email become placeholders.
4. Press **Verify chain**, then **Tamper #0 (demo)**. The page reports the changed entry.
5. Read the re-identification panel. All 20 rows are unique on birth year, short postcode and visit month, although names are hidden.

## What it does

| Part | What it does |
|---|---|
| Access console | Requests one field of one record as a role, with or without re-identifying |
| De-identified surface | Shows some of the stored records, with stand-in codes and coarse values |
| Provider outcome score | Ranks providers from outcome and amount fields |
| PHI in free text | Finds identifiers in a note and replaces them |
| Re-identification risk | Measures how many records stay unique on birth year, postcode and date |
| Tamper-evident access audit | Lists decisions and checks the hash chain |
| Engine diagnostics | Shows which detector answered |

## How the AI is kept honest

- **Re-identifying a field checks role and purpose.** On a field request, only the care coordinator role may re-identify, and only for treatment or care coordination. There is no login, so a caller can claim that role.
- **Names and member ids are stored as keyed codes.** The key defaults to a value written in the public source. Set `FIELD_VAULT_TOKEN_KEY`, or a guessed name can be turned into its code by anyone.
- **Code does the replacing, from the spans the detector returns.** A reply with text but no JSON object leaves the note unchanged.
- **The offline detector is narrow.** It reads only the text after the last line break. It looks for common email forms, phone numbers like 415-555-1071, social security numbers like 123-45-6789, dates like 1972-03-14 and names on the sample list. A new name can pass, or be replaced only in part.
- **The audit log is hash-chained.** Verification reports an entry that no longer matches its hash. Someone who rewrites the hashes, or drops entries from the end, can go unnoticed. A reset clears the log.

![A note with its identifiers replaced, and the audit log below](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/field-vault/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Policy check]
  P --> S[De-identified records]
  P -->|re-identify| V[Vault of originals]
  P --> L[Hash-chained audit]
  A --> D[Note detector]
  D -->|optional| M[Model provider]
  D --> R[Code redaction]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Codes and log | HMAC and SHA-256 from the standard library |
| Model | Optional: Anthropic, OpenAI, Ollama, OpenRouter or a gateway |
| Page | One HTML file with its script inline |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/field-vault
pip install -e ".[dev]"
pytest -q
uvicorn field_vault.api:app --port 8012
```

With no keys, no gateway address and no local Ollama, the offline detector answers. The page sends a routing mode of its own with notes, so `LLM_MODE` alone does not keep a note local.

## Technical details

- **Where notes go:** with a model provider available, the note text can be sent to it. With a saved auto or local routing mode, **Detect & redact** first tries a local Ollama from your browser. **Run benchmark** sends the note in several modes, paid ones included.
- **Raw notes:** the note endpoint, given only a record id, returns the identifiers found in that record's raw note, with no role check.
- **Open endpoints:** the records, the audit log, the tamper demo and the reset have no role check.
- **Audit entries:** the field's value is not copied in. For a known record, the role, field and purpose you send are logged as typed.
- **Scores on the sample notes:** the offline detector finds all of them because it was built around the same names and formats. It says little about new text.
- **Coarsening:** a date of birth becomes a year, a postcode its first three digits and a visit date a month. Grouping by birth decade gives groups of at least 3.
