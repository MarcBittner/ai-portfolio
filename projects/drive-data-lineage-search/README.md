# drive-data-lineage-search

Training data for an autonomous-driving model has to be found, curated and traced. This demo mines rare events from drive-log clips, adds them to a versioned training set, and answers the question a safety review asks: which data did this model see, and can its evaluation be trusted?

**Live:** https://drive-data-lineage-search-demo.tanglement.dev. Synthetic data: 1,440 clip descriptions from 120 drives, generated from a fixed seed. The free host sleeps when idle, so the first load can take a minute.

## Try this (about 3 minutes)

1. Search `person on a bike cuts in after dark`, then narrow it to fog. The filter runs inside LanceDB before the vector search.
2. Add the hits to `perception_train`. That writes a new Lance version and shows what changed.
3. Run the release gates: both fail. Drives are split across training and safety eval, and one label batch swapped cyclists and pedestrians. Trace that batch to the datasets and models it reached.
4. Rebuild: split by drive, quarantine the batch, register a new model. Both gates pass, and the old versions stay readable.

## Why it is built this way

- A split by clip looks fine and leaks: clips from one drive share road, light and weather, so the model is scored on scenes it has seen.
- Lineage has to be queryable forward. When a label batch turns out to be wrong, the useful answer is the list of dataset versions and models that contain it.
- Dataset versions are Lance table versions, so "what did model 1 train on" is a read, not a reconstruction.

## What it does not claim

- The embedder is a rule-built concept map standing in for a trained multimodal model, and clips are text, not video or sensor data.
- The bad batch is planted. The auto-labeller that catches it reads the same text the label describes, so it is far more reliable here than on real sensor data.
- One process and local storage. Spark and Iceberg are not used; no scale or latency figure is claimed.

## Run locally

```bash
pip install -e .[dev]
uvicorn drivedata.api:app --port 8000
pytest -q
```

## Technical details

Python 3.11, FastAPI, LanceDB, PyArrow, NumPy. `GET /health`, `GET /state`, `GET /lineage?batch=`, `POST /search`, `POST /curate`, `POST /rebuild`, `POST /reset`. 256-dimension hashed concept vectors, cosine distance, SQL prefilter. The clip generator and embedder are shared with [av-event-mining-search](../av-event-mining-search).
