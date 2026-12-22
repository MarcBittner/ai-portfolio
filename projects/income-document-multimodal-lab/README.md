# income-document-multimodal-lab

A lender reads pay statements to verify a borrower's income. Which document model is safe to put in that path? This lab trains small PyTorch transformers that see each word's text, its position and the pixels around it, compares them with a hand-written rules baseline, and holds each candidate behind a release gate.

All statements are synthetic.

## What it shows

The model with the best score on clean pages reads every field correctly there. It learned that the current-period column is the shaded one, so when a photocopy drops the shading it reads about a third of fields wrong. The release gate blocks it. The same network trained on damaged copies of the same pages holds up, and ships.

## Try this (about three minutes)

1. Read **Statement 1** with *Text + layout + image*. All seven fields are right.
2. Tick **Shading lost** and read it again. The year-to-date gross and this period's gross swap places, and the page's own sums send fields to a person.
3. Compare the approaches in the table.
4. Run the release gate, then change the candidate to the model trained on damaged scans and run it again.
5. Score a model on 40 new pages.

## Run it locally

```bash
cd projects/income-document-multimodal-lab
pip install -e ".[dev]" --extra-index-url https://download.pytorch.org/whl/cpu
uvicorn incomedocs.api:app --port 8080
python -m incomedocs.train   # rebuilds every checkpoint and the results table, a few minutes on 4 CPU threads
pytest -q
```

## Technical details

- **Stack:** Python 3.11, PyTorch 2.16 (CPU), FastAPI, one static page.
- **Model** (`model.py`): per word, a character convolution (text), an MLP over box coordinates (layout) and a small CNN over the surrounding pixels (image), then a two-layer transformer encoder across the page. About 130k parameters.
- **Variants** (`train.py`): text; text + layout; text + layout + image; the same after self-supervised pretraining on unlabelled pages and fine-tuning on 96 labelled ones; the same trained on copies with shading removed and grain added.
- **Harness** (`evaluate.py`): each field is read right, read wrong or left for a person, on four slices: seen layouts, a new layout, shading lost, grainy scan. Confidence thresholds are chosen on separate validation pages.
- **Gate:** a candidate is blocked if on any slice it gets more fields wrong than production, or reads fewer.
- **Checks:** gross minus deductions must equal net, and year to date cannot be below this period, or the field goes to a person.
- **Reproducibility:** fixed seeds, a data hash in `artifacts/results.json`, and a test that re-scores the committed checkpoints.
- **Limits:** these are small models trained here from scratch on generated pages, not a fine-tuned foundation model, and the numbers say nothing about real documents. The model picks one word of a name and the page shows the words printed beside it. Serving is CPU only.
