# patient-risk-model-attack-bench

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://patient-risk-model-attack-bench-demo.tanglement.dev

![attack results for the admission risk model](docs/screenshot.png)

A primary care network uses a model to decide which patients to call first. This demo attacks that model, its training data and the notes going to a language model. It shows which release limits are broken and which control fixes each one. All patients and notes are invented.

## Try it

1. Read the banner: **Release blocked: 5 of 5 attacks are over the limit.**
2. Tick **Quarantine feeds that break from history**. That row turns to **Pass** and the banner drops to 4 of 5. Open **Data feeds used for training** to see the tampered claims file marked **Quarantined**.
3. Press **Turn on all controls**. The banner reads **Release allowed**. Open **What the language model would receive** to see what was redacted, held or blocked.
4. Press **Review yesterday's API traffic**. The key `vendor-sandbox` raises an alert.
5. Press **Revoke key**, read the incident record, then press **Try the key again**: **Refused: key revoked**.

## Why it is built this way

- Each finding is a number measured by running the attack on a trained model, with a limit that blocks the release.
- Controls have costs, so the page shows them. Ranking from chart data only finds slightly fewer admissions, and only one of the four notes reaches the language model.
- Controls interact. Regularizing the model stops the training data leak but makes the model easier to copy, so the theft control has to hold on every model variant.
- Patterns cannot find a relative's name in free text. Notes that mention one are held instead of trusting redaction.

## Technical details

- Python 3.11, FastAPI, scikit-learn random forests, numpy. One page of plain HTML and JavaScript.
- Attacks: model extraction with a surrogate regressor, membership inference scored by AUC, evasion by editing self reported fields, label poisoning of one training feed.
- The attacks run once when the image is built and the results are saved. The page reads them.
- `POST /api/score` with an `X-API-Key` header returns a risk band, allows 100 calls a key a day and refuses revoked keys. Revocations are in memory and shared by visitors.
- The traffic log is generated. The detector checks call volume and how far inputs sit from real patients.
- Tests cover every combination of controls, the feed screen, note screening, the daily limit and revocation. CI runs them.
- Not included: a live language model, sign-in, a database, deep learning models.

```sh
docker build -t attack-bench . && docker run -p 8080:8080 attack-bench
```
