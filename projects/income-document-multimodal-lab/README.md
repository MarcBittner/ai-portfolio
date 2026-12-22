# income-document-multimodal-lab

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://income-doc-lab-demo.tanglement.dev

![a pay statement read by the model with wrong values caught](docs/screenshot.png)

A lender reads pay statements to check a borrower's income. The model that scores best on clean pages can fail badly on a photocopy. This lab compares several small document models with hand-written rules, shows that failure, and blocks the unsafe model from release. All statements are synthetic.

## Try it

1. Under **1. Read a pay statement**, keep Statement 1, choose **Text + layout + image** and press **Read statement**. All 7 fields are right.
2. Tick **Shading lost, as on a photocopy** and press **Read statement** again. This period's gross and the year-to-date gross swap, and the page's own sums send 4 fields to a person.
3. Under **3. Try to ship one**, press **Run the release gate**. The result is **Blocked**, with the slices that got worse.
4. Set the candidate to **Text + layout + image, trained on damaged scans too** and run the gate again: **Ships: no slice gets worse.**
5. Press **Score the selected model on 40 new pages** to check the model from step 1 on fresh pages.

## Why it is built this way

- The gate compares slices (seen layouts, a new layout, lost shading, grainy scans) instead of one average, because an average hides the photocopy failure.
- Arithmetic is checked on every read: gross minus deductions must equal net, or a person looks at it.
- The fix is in the training data: the same network trained on damaged copies holds up.

## Technical details

- Python 3.11, PyTorch 2.16 (CPU), FastAPI, one static page.
- `model.py`: per word, a character convolution (text), a small network over box position (layout) and a small CNN over the pixels around it (image), then a two-layer transformer across the page. About 130k parameters.
- `train.py` builds every variant and `python -m incomedocs.train` rebuilds them; `evaluate.py` scores each field as right, wrong or left for a person, with thresholds chosen on separate validation pages.
- Tests (pytest) re-score the committed checkpoints against the published numbers and cover the gate and the sum check.
- Not included: real documents. These are small models trained from scratch on generated pages, not a tuned foundation model, and the numbers say nothing about real statements.

```sh
docker build -t income-document-multimodal-lab . && docker run -p 8080:8080 income-document-multimodal-lab
```
