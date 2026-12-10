# eye-photo-timeline-review

Eye problems change between visits. In this demo a patient sends a phone photo of their eye from home, the pipeline checks that the photo is readable, measures redness and any pale spot on the cornea against the patient's first photo, adds what the patient reported, and proposes a next step. An optometrist confirms, changes or rejects it, and that decision joins the patient's long-term record.

**Live:** https://eye-photo-timeline-review.demo.tanglement.ai

Every patient and every photo is synthetic: the images are drawn by code. Nothing here is medical advice or a measure of clinical accuracy.

## Try this (about 3 minutes)

1. **Patient A** is loaded. The eye was healing, then week 3 shows a new pale spot in a contact lens wearer who has been skipping drops. The proposal is **see today**, with each reason listed.
2. Press **Confirm**, then **Show this patient's record**: images, symptoms, doses and the clinician decision in one timestamped stream.
3. Pick **Patient B** and switch the pipeline to **v1-raw-colour**. A warm lamp now reads as a redder eye. The current pipeline corrects for the lamp colour.
4. Under "Send a new photo" press **Too dark to read** or **Blurry photo**: the patient is asked to retake it, and no measurement is made.
5. Press **Write with live model** for the patient message, then read the evaluation table.

## Why it is built this way

- **A bad photo is a first-class result.** Home photos are dark, blurry or lit by orange bulbs. Reading them anyway produces false alarms and false reassurance, so quality is checked before anything is measured.
- **Change matters more than a single image.** Each photo is compared with the same patient's first one.
- **Code decides the next step, the model only words it.** A model message that adds a number or a diagnosis, reassures falsely, or drops "today" is rejected and the built-in message is shown, labelled as such.
- **The optometrist closes the loop.** Every confirm or reject is stored next to the image measurements and pipeline version, which is the labelled data the next model needs.
- **A new pipeline version has to earn it.** It ships only if it catches every new spot in the labelled set and rarely raises a false alarm.

## Run locally

```
./run.sh setup && ./run.sh serve        # http://127.0.0.1:8071
./run.sh test
python -m eye_timeline.cli              # the evaluation; exits 1 if production is blocked
```

Set `LLM_GATEWAY_URL` to use a model; without it the page works with the built-in messages.

## Technical details

- Python 3.11, FastAPI, one static page. No image libraries: photos are drawn and encoded as PNG with the standard library. Reviews are kept in memory and reset on restart.
- `images.py`: a synthetic eye from redness, spot size, light, lamp warmth, blur and a seed.
- `vision.py`: brightness and sharpness gate; the iris is located from its dark pixels; the corneal glint is used as a white reference; redness is measured on the white of the eye and pale area inside the iris circle. `v1-raw-colour` skips the gate and the white balance. This is classical image processing standing in for a trained segmentation model; the interface (photo in, quality and measurements out, versioned) is where one would plug in.
- `agent.py`: the follow-up steps (quality, comparison, symptom screen, dose log), the action floor, and the checked model message.
- `evals.py`: 32 labelled pairs in four classes, scored per class, with the ship gate. The thresholds were set on synthetic photos like these, so the scores show behaviour and catch regressions only.
- Container: `Dockerfile` listens on `$PORT`, `GET /health`, 256 MB.
