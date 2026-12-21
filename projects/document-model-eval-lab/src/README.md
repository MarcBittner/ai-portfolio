# Document model eval lab

A small lab for one question a lending AI team faces: **which document-classification model do we ship, and what will it save us?**

It trains and fine-tunes several candidates on a labelled sample of lending documents (pay stubs, W-2s, bank statements, tax returns, appraisals, title commitments, notes, insurance declarations), compares them on one test set, runs release gates, and re-ranks the automation opportunities by what the measured model can really deliver. The documents are synthetic text, so nothing here is a real file.

## Try it (about 3 minutes)

1. Open the page and press **Run experiment** with 32 labelled documents. The fine-tuned models beat training from scratch, and the table shows why one is recommended.
2. Move the slider to 128 and run again. A from-scratch network now scores highest on F1 but fails the calibration gate: it is confidently wrong. The recommendation changes.
3. Press **Show learning curve** to see fine-tuning win when labels are scarce and from-scratch catch up when they are not.
4. Under "Try a document", generate a noisy scan and classify it. Low confidence goes to human review.
5. Read the ranked opportunities and the model card at the bottom.

## What is in it

- **Reusable components**: every model has the same four calls (`fit`, `adapt`, `predict_proba`, `n_params`), so the harness, registry and a team's own service can swap one for another.
- **Evaluation harness**: one function produces the same report for any candidate: macro-F1, clean versus scanned slices, calibration error, per-type F1, latency, size.
- **Release gates**: macro-F1, scanned-slice F1, calibration, margin over a rules baseline, and no regression against the shipped model.
- **Recommendation**: the smallest candidate within 0.01 macro-F1 of the best one that passes every gate.
- **Opportunity ranking**: hours saved per month per unit of effort, from the auto-accept share the model reaches at each workflow's accuracy target.

## Technical details

Python 3.11, FastAPI, NumPy. The networks (multinomial logistic regression and a one-hidden-layer ReLU network with Adam) are written in NumPy so the lab runs in a small container; the interface is the point and a PyTorch model drops in behind it. Features are hashed unigrams and bigrams (2048 dimensions). "Base" models are pretrained on generic documents that carry only shared cue words; fine-tuning continues from those weights on a small proprietary-style sample, with the first layer frozen or trainable. Scan noise is character substitution. Everything is seeded.

```
pip install -e ".[dev]"
pytest
uvicorn doc_model_lab.api:app
```
