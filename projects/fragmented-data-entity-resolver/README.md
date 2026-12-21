# fragmented-data-entity-resolver

![entity resolver](docs/screenshot.png)

Two datasets run on the same engine. The site opens on **college transfers**; the **customer records** version is one click away at `/customer`.

## College transfers (opens first)

Portal entries, new-school rosters and JUCO records list the same athletes with nicknames, typos, abbreviated schools, position changes and missing fields, and with no shared ID. The app works out where each portal entry landed. Athletes and schools are made up.

1. **1 · Transfers**: every portal entry, its destination, and the rule or reviewer that linked it.
2. **2 · Review queue**: same-name athletes the rules will not link. **Ask AI** gives a verdict and the fields it relied on; a person approves or rejects, and the destination updates.
3. **4 · Accuracy**: precision and recall per source pair against the hidden answer key. The rules alone link 58 of 72 true pairs with no wrong links; the rest go to a person.

The traps are brothers from the same town, two athletes with the same name and position, and a namesake in another sport. Listings are public, so nothing is masked in this version. Code: `src/resolver/sports.py`, gate: `src/resolver/gate_sports.json`.

## Customer records (`/customer`)

Customer records for the same people sit in three systems (a CRM, a billing tool, a support desk) under different spellings, nicknames, phone formats and the occasional swapped birth date. This app links them into one entity per person without letting the matching step see anyone's raw data, asks an AI to triage the unclear cases, and keeps a person in charge of the final call.

**Live:** https://fragmented-data-entity-resolver.demo.tanglement.ai (synthetic data; decisions you make are kept in memory and can be reset)

## Try this (about 3 minutes)

1. Open **Customer records**. **1 · Link** shows 134 records, 8,911 possible pairs, the 528 that survive blocking, and how many were merged by rule, sent to review, or rejected.
2. **2 · Entities**: each person is one entity. Every field says which record it came from and every link says which rule joined it. Values are masked.
3. **3 · Review queue**: ten grey-zone pairs. Press **Ask AI** on one: it answers with a verdict, the fields it relied on and a short reason, and the page says which model tier answered. Approve or reject. Namesakes with different emails are the traps.
4. **Audit log** lists your decision and whether you overrode the proposal.
5. **4 · Eval**: precision and recall per source pair against the hidden answer key, three ways (rules only, rules plus proposer, plus reviewer), and the regression gate.

## Why it is built this way

- **Tokens, not records.** Each source normalises its own data and sends keyed hashes for exact fields (email, phone, birth date) and Bloom-filter encodings for names and addresses. The linker never holds an email address. The **Sources vs linker view** tab shows both sides.
- **Rules decide the clear cases.** Shared email, phone plus birth date, and similar rules merge; vetoes (conflicting birth dates, same surname but a different given name) keep households and twins apart.
- **The AI only proposes, and only on the grey zone.** It sees a masked match card. If it cites evidence that the card does not contain, the proposal is downgraded to "unsure". If the model tier is offline or fails, a rule-based proposer answers and the label says so.
- **A person approves.** Nothing the AI says changes an entity until someone clicks.
- **Measured.** `./run.sh eval` prints the same table every time and exits non-zero if a floor in `src/resolver/gate.json` is broken.

## Run locally

```bash
./run.sh setup
./run.sh serve     # http://127.0.0.1:8031
./run.sh eval
./run.sh test
```

Set `LLM_GATEWAY_URL` to use a model for proposals; without it the rule-based proposer answers.

## Technical details

- Python 3.11, FastAPI, one static page. No database: state is in memory and rebuilt on start. Container runs read-only as a non-root user and listens on `$PORT`; `GET /health`.
- `data.py`: 40 people plus 9 trap entities (4 household members, 2 twins, 3 namesakes), spread over three sources with typos, nickname forms, day/month swaps, alternate email forms and phone formats. Fixed seed, 134 records, 124 true pairs.
- `tokens.py`: HMAC-SHA256 tokens (`LINK_SALT`, a public demo default), 512-bit Bloom filters over character bigrams with 4 hashes, Dice similarity. Email normalisation strips `+tags` and Gmail dots. Date-of-birth tokens include the day/month swap.
- `rules.py`: blocking on shared email, phone, birth-date or surname-fragment tokens, then ordered rules R1 to R4, vetoes V1/V2 and a weighted score for the grey zone.
- `ai.py`: masked match card, JSON verdict `merge | no_merge | unsure`, cited fields validated against computed agreement, 70-token cap. Calls `POST $LLM_GATEWAY_URL/v1/chat/completions` and reports `x_tier`.
- `engine.py`: union-find clusters, per-field provenance with source priority CRM, billing, support, audit log.
- `evaluate.py`: pairwise precision, recall and F1 after transitive closure, per source pair, plus false positives by trap type. The "reviewer" row uses the answer key as a simulated reviewer and is an upper bound. The live-model score is shown separately on the Eval tab from the proposals you asked for.
- Limits: the salt is public and the data synthetic, so this demonstrates the shape of privacy-preserving linkage rather than a security guarantee. All visitors share one in-memory session.
- Tests: `tests/test_resolver.py` covers determinism, normalisation, Bloom tolerance, the no-raw-fields property, vetoes, exact eval reproduction, gate tripping, citation validation, gateway fallback labels and the API flow.
