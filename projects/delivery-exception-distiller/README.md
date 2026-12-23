# delivery-exception-distiller

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://delivery-exception-distiller-demo.tanglement.dev

![release desk with the baseline table, training data and a passed release gate](docs/screenshot.png)

A parcel carrier's drivers type a short note when a stop goes wrong, and the note decides what happens next: text the customer, fix the address, open a claim, send a person. Keyword rules get this wrong often, and calling a large language model on every note is slow and costs money. This demo sets a baseline, trains a small model to take over, and only lets it go live if it passes on notes it never saw. All notes, prices and volumes are invented.

## Try it

1. Press **Train: distill only**. After a few seconds the gate reads **BLOCKED**: it misses a safety note and passes too many notes back to the large model. **Ship release** stays greyed out.
2. Press **Train: distill and fine-tune**. The gate reads **PASSED** with a release id. Press **Ship release**, and **Live** changes to *Distilled + fine-tuned*.
3. Under **4. Route a driver note**, press **Route note**. The sample note reports a loose dog, so it goes to a person whatever the model thinks.
4. Press **Run a day after the driver app update**. Drivers now write new codes, most notes fall back to the large model and an **ALARM** appears.
5. Press **Add reviewed notes to training data**, then **Train: distill and fine-tune**, **Ship release**, and the update day again. It reads **Within limits**. **Roll back** returns the previous release.

## Why it is built this way

- **The baseline comes first.** Today's rules and the large model sit in the same table as the candidate, with wrong routes per day priced at your own volume and cost.
- **Test notes are phrased differently from training notes,** and copies of them are removed from the training data, so a score cannot come from memory of the same sentence.
- **Hard cases are gated one group at a time** (negation, driver shorthand, two problems in one note). A good average cannot hide a failing group.
- **Safety and doubt have their own paths.** Safety words send a note to a person, and a low-confidence note goes to the large model.

## Technical details

Python, FastAPI, NumPy, one static page. No database. Visitors share one state, and a restart or **Reset demo** clears it.

- The small model is a linear softmax classifier over hashed words, word pairs and letter triples. It is first trained on the large model's probability rows (distillation), then trained further on reviewed labels, with part of the first set replayed.
- The release id is a hash of the weights and the data settings, so the same inputs give the same id.
- `data.py` invents the notes, `model.py` holds the model, rules and safety guard, `pipeline.py` builds the data, gates, ships and monitors.
- Tests cover the data cleaning, both gate outcomes, ship and rollback, the reproducible id, the safety path, the drift alarm and the API. CI runs ruff and pytest.
- Not included: no language model is called or fine-tuned. The large model is a stand-in that answers from the true label with a fixed error rate, so its scores, price and speed are assumptions. The hard cases share words with the reviewed corrections, which is why fine-tuning fixes them. Real driver notes would be far more varied than these.

```sh
docker build -t delivery-exception-distiller . && docker run -p 8080:8080 delivery-exception-distiller
```
