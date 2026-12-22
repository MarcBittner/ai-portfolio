# drive-data-lineage-search

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://drive-data-lineage-search.demo.tanglement.ai

![release checks failing on a training set, with the bad label batch traced](docs/screenshot.png)

A team training a self-driving model has to find rare road events, add them to the training data, and later answer a safety review: which data did this model see, and can its test result be trusted? This demo does all of that and finds two faults that make the test result worthless. The data is invented: 1,440 written clip descriptions from 120 drives.

## Try it
1. Under **Mine events**, keep the text `person on a bike cuts in after dark`, choose **fog** and press **Search**. You see the closest matching clips.
2. Press **Add these clips to perception_train**. A new dataset version is written and the change is shown.
3. Press **Run release gates**. Both fail: the same drives are in training and safety testing, and one label batch is mostly wrong.
4. Press **Trace the bad label batch** to see which dataset versions and models contain it.
5. Press **Split by drive, quarantine, rebuild**. Both gates pass, a new model is registered and the old versions stay readable. **Reset demo** starts over; visitors share it.

## Why it is built this way
- Splitting by clip looks fine and leaks: clips from one drive share road, light and weather, so the model is tested on scenes it has seen.
- When a label batch is wrong, the useful answer is the list of dataset versions and models that contain it.
- Dataset versions are Lance table versions, so "what did this model train on" is a read, not a reconstruction.
- The weather filter runs inside the database before the similarity search, so a rare condition is not crowded out.

## Technical details
- Python 3.11, FastAPI, LanceDB, PyArrow, NumPy. 256-number hashed concept vectors, cosine distance.
- `GET /health`, `GET /state`, `GET /lineage?batch=`, `POST /search`, `POST /curate`, `POST /rebuild`, `POST /reset`.
- The clip generator and embedder are shared with [av-event-mining-search](../av-event-mining-search).
- Tests (pytest) cover versioning, the lineage of the bad batch and both gates before and after the rebuild.
- What it does not claim: a rule-built concept map stands in for a trained multimodal model, and clips are text, not video or sensor data. The bad batch is planted, and it is far easier to catch here than on real sensor data. One process with local storage; no Spark, Iceberg, streaming, or scale or latency figure.

```sh
docker build -t drive-lineage . && docker run -p 8080:8080 drive-lineage
```
