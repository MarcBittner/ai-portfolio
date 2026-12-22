# floorplan-review-portal

An AI system can now propose a floor plan in seconds. Someone with drafting judgment still has to say which of two proposals is better, what is wrong with each, and which automated warnings are worth acting on.

This is a small browser portal for that job. Each task is a written building design prompt and two anonymized solutions, drawn from their DXF files, each with a PDF design report. Prompts, plans and the answer key are invented.

## Try it (about three minutes)

1. Pick a design prompt. Read it, then compare solutions A and B.
2. Rate each for physical fit, code soundness, completeness and usability, choose one and write the main flaws.
3. Press **Show automated check results**. Mark each as real and major, real but minor, or a false alarm. Some are false alarms on purpose: a storage closet does not need a window.
4. Confirm or change your preference and submit. You see where you agree with the answer key, and can download the review as a PDF.
5. Download a DXF, edit it, and upload it to run the same checks on your version.

## What it does not do

The thresholds are illustrative and are not a statement of the Ontario or National Building Code. Plans are single-storey rectangles. 3D STEP files are not handled.

## Technical details

Python, FastAPI, ezdxf for writing and reading DXF, fpdf2 for PDF reports, plain JavaScript and SVG in the browser. Every drawing shown and every check run goes through the DXF file, not the data it was generated from. No model is called and nothing is stored.

```sh
pip install -e '.[dev]' && pytest -q
uvicorn floorplan_review.api:app --port 8080
```
