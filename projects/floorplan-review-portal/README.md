# floorplan-review-portal

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://floorplan-review-portal-demo.tanglement.dev

![two floor-plan solutions side by side with ratings below](docs/screenshot.png)

An AI system can propose a floor plan in seconds. Someone with drafting judgment still has to say which of two proposals is better, what is wrong with each, and which automated warnings are worth acting on. This is a small browser portal for that job. The design prompts, plans and answer key are invented.

## Try it

1. Choose a **Design prompt**. Read it, then compare **Solution A** and **Solution B**. Each has a **DXF** download and a **PDF design report**.
2. For each solution, set **Physical fit**, **Code soundness**, **Completeness** and **Usability**. Pick a **Preferred solution**, write at least 20 characters about **the most important flaws**, and press **Show automated check results**.
3. Mark each result as major, minor or a false alarm. Click a result to see it on the drawing. Some are false alarms on purpose: a storage closet does not need a window.
4. Set **Final preference** and press **Submit review**. You see where you agree with the answer key, and can press **Download review record (PDF)**.
5. Under **Check your own drawing**, upload a DXF you downloaded and edited. The same checks run on your version.

## Why it is built this way

- Every drawing shown and every check run is read back from the DXF file, not from the data that made it, so an edited or uploaded drawing is judged the same way.
- The answer key is only returned after a review is submitted with every result marked, so the reviewer's judgment comes first.
- Some warnings are deliberately wrong, because deciding what to ignore is half of the job.
- Nothing is stored and no model is called, so anyone can try it without an account.

## Technical details

- Python 3.11 and FastAPI. ezdxf writes and reads DXF, fpdf2 makes the PDF reports, and the screen is plain JavaScript and SVG.
- One container. Tests cover the DXF round trip, the checks, the scoring, the PDF downloads and the upload limits.
- Not included: the thresholds are illustrative and are not a statement of any building code. Plans are single-storey rectangles. 3D STEP files are not handled.

Run it:

```sh
pip install -e '.[dev]' && uvicorn floorplan_review.api:app --port 8080
```
