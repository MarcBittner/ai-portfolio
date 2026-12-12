# Vet radiology desk: AI reads a clinician can trust

A veterinary practice sends X-ray studies to radiologists, and an AI model writes a preliminary read for each one. The hard part is not the model, it is what the people downstream see: a collapsed dog with a possible pneumothorax needs a radiologist paged now, a blurry image needs new views before any AI read is worth showing, and an AI "normal" on a patient the clinic describes as struggling to breathe must never reach the vet as normal. This desk decides that for each study, drafts the message, waits for a clinician to approve, and keeps an audit log.

**Live demo:** https://vet-radiology-ai-case-desk.demo.tanglement.ai

## Try it (about three minutes)

1. **VR-4101** is a dog with labored breathing and a 92% pneumothorax read. Click **Work this study**: the desk pages the on-call radiologist with the AI read attached.
2. Click **Try an overconfident message**. The checker blocks it (certain diagnosis, treatment advice, "no radiologist needed"). Click **Restore draft**, then **Approve**.
3. Open **VR-4107**: the AI says normal at 94%, but the note says the dog collapsed and has pale gums. The read is not published as normal; a radiologist reads first.
4. Open **VR-4105**: image quality 41 of 100. The AI read is not shown; the technician is asked to repeat the views, in a message that names no finding.
5. Open **VR-4106**: a rabbit, outside the species the model was checked on. The AI read is hidden.
6. Open **VR-4109**: a 78% fracture read. Publishing early to the vet needs a written reason.
7. Switch practice. Each practice sees only its own studies.

All practices, animals and reads are invented. Nothing is sent anywhere.

## Why it is built this way

- **Code decides, the model writes.** Who is paged, what is shown and what is held back come from tested rules with the evidence listed. The model only words the message.
- **Trust is a product feature.** Every AI read carries a "preliminary" label, its confidence and the image quality, and the vet is never told a read is certain.
- **Every draft is checked.** A message is blocked if it contains a number not in the record, names a finding the AI did not report, states a diagnosis as certain, gives treatment advice, removes the radiologist, or (for a vet) omits "preliminary". Edits are checked again.
- **A clinician approves.** Publishing before the radiologist needs a written reason. A study can only be actioned once, even with two simultaneous approvals.
- **It still works without a model.** If the model is slow, unavailable or its draft is rejected, a built-in template is used and the page says so.

## Run it

```bash
docker build -t vet-desk .
docker run -p 8080:8080 vet-desk                    # then open http://localhost:8080
```

For development:

```bash
pip install -e ".[dev]"
pytest -q
python -m vetrad.evals                              # regression gate, offline
PYTHONPATH=src python -m vetrad.boot && PYTHONPATH=src gunicorn vetrad.wsgi --bind :8080
cd web && npm install && npm run dev                # React front end with an API proxy
```

## Technical details

| Part | What it is |
|---|---|
| Front end | React + TypeScript (Vite), built into the same container |
| API | Python, Django, served by gunicorn |
| Database | SQLite by default; Postgres when `DATABASE_URL` is set |
| Model | `LLM_GATEWAY_URL`, any OpenAI-compatible endpoint; unset means templates only |

- `src/vetrad/resolver.py`: AI flag, confidence, image quality, species and clinic note to one proposed step (page now, page with caveat, radiologist first, hide the AI read, repeat views, publish preliminary, publish early with a reason).
- `src/vetrad/drafts.py`: prompt, template and the message checker.
- `src/vetrad/service.py`: the workflow. Every lookup is scoped to a practice; approval is a conditional update.
- `src/vetrad/evals.py`: hand-labelled cases for the rules and the checker. It measures those, not model quality.

What a production version would need and this does not have: sign-in (the practice is a request header here), real DICOM and PACS transport, a validated imaging model, streaming reads and protected-data handling.
