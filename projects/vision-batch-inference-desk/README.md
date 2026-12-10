# vision-batch-inference-desk

Running a detection model once is easy. Running it over a huge pile of images on rented GPUs is where the money goes: nodes get reclaimed mid-batch, a batch does not fit in memory, storage times out, some files are corrupt, and the GPUs sit idle waiting for data. This demo is that layer: batch inference with a pluggable model, leases and retries, results in a document store you can query, and a report of where every GPU second went.

**Live:** https://vision-batch-inference-desk.demo.tanglement.ai · Synthetic street-camera frames; GPU time and faults are simulated, predictions are computed from the pixels.

## Try this (about 3 minutes)

1. Press **Run on a fresh job**. Two spot GPUs are reclaimed, storage times out, three files are corrupt. Every other frame is processed once, and the redelivered batches are absorbed as duplicate writes.
2. Press **Run the same job again**: everything is already stored, so nothing is computed.
3. Set **Batch** to 64: the pipeline hits out-of-memory, halves the batch and carries on. Untick **prefetch** and compare GPU utilisation and cost per million frames in the report table.
4. Press **Find the cheapest pool** for a deadline. It sweeps GPU count and batch size and shows the trade between speed and cost.
5. Press **pedestrians at night**. A language model writes the filter, code checks it, the store returns the frames with boxes.
6. Press **Run the evaluation**: the small detector is as good as the large one in daylight and finds nothing at night or in fog. That is the case for paying for the large one.

## Plug in your own model

A model is a class with a spec (memory and timing profile) and a `predict`. Register it and it gets scheduling, retries, storage, querying and costing with no other change:

```python
@register
class CustomerGlareCheck:
    spec = ModelSpec("custom-low-light", "0.1", "tagging", 2, 30, 0.02, 0.1, 2,
                     "A customer plug-in: tags frames too dark to trust.")

    def predict(self, frame):
        mean = sum(frame.pixels) / len(frame.pixels)
        return {"low_light": mean < 60, "mean_brightness": round(mean, 1)}
```

## Why it is built this way

- **Idempotent writes** keyed on frame, model version and content hash. A lease that expires can be replayed safely, a rerun is free, and a new model version recomputes only its own results.
- **Checkpoint every batch.** A reclaimed node costs one batch, not a shard. Untick the box to see the wasted seconds.
- **Out-of-memory is a scheduling event**, not a failed job: split and continue.
- **Corrupt input stops retrying** after three tries and is listed for a person.
- **Cost is a first-class output.** Utilisation, time waiting on data, weight loading and idle time are reported separately because each has a different fix.
- **The model proposes, code decides.** The language model only turns a sentence into four fields; any value outside the schema, or not supported by the request, is rejected and a rules parser answers instead. The page says which one did.

## Run locally

```bash
cd projects/vision-batch-inference-desk
./run.sh setup && ./run.sh serve   # http://127.0.0.1:8141
./run.sh test && ./run.sh eval
```

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).

## Technical details

- Python 3.11, FastAPI, pydantic; one static page; no database server. Container serves on `$PORT`, `GET /health`, 256 MB.
- `dataset.py`: 480 seeded 64x40 RGB frames from four cameras (day, night, fog) with ground-truth boxes for vehicles, pedestrians and signs; three frames are corrupt.
- `models.py`: the registry and four models. The two detectors are connected-component detectors over a colour mask, not neural networks: the small one thresholds absolute colour, the large one brightness-normalised colour. Their timing and memory profiles are made up to look like a small and a large GPU model.
- `pipeline.py`: shards of 32 frames, leases, a virtual clock per worker, spot reclaim, storage retry, out-of-memory split, dead letters, prefetch, per-batch checkpoint, cost at $0.80 per GPU hour. Each simulated frame stands for 25 real ones so the times are readable. `plan()` sweeps up to 8 GPUs and five batch sizes.
- `store.py`: an in-memory document store with Mongo-style filters (`$elemMatch`, `$lt`, `$in` and friends), upsert by key and secondary indexes on model, condition, camera and labels. It stands in for MongoDB; nothing here talks to a real one.
- `ask.py`: the shared model gateway (`LLM_GATEWAY_URL`) with a 60-token JSON reply, validated against the schema and the request.
- `evaluate.py`: recall and precision per class and per lighting condition at IoU 0.4, with a regression gate. The frames and the detectors were written together and the colours are clean, so the large detector's near-perfect score says nothing about real images; the table is there to show the evaluation and the gap between two models.
- **Not claimed:** no GPU, no PyTorch, no Kubernetes and no object storage is used. The scheduling, retry, idempotency, query and cost logic is real code covered by tests (`pytest -q`, `ruff check src tests`).
