# document-model-eval-lab

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://figure-document-model-eval-lab-demo.tanglement.dev

![model comparison table and release gates](docs/screenshot.png)

For a lending team that has to sort incoming documents (pay stubs, tax returns, bank statements, appraisals and others). Which model should it ship, and how much work would that save? The lab trains several candidates, tests them on the same documents, and only recommends one that passes fixed release checks. All documents are invented text.

## Try it
1. Press **Run experiment** with the slider at 64. A table compares a keyword-rules baseline with five trained models. The recommended one passes 5 of 5 gates.
2. Read **Recommendation and release gates**: each gate shows the measured number against its limit.
3. Move the **Labelled documents available** slider to 32 and run again. No candidate passes every gate: the best one is now slightly worse than the model already in production.
4. Press **Show learning curve**. With few labels, starting from a base model wins. With 128 or more, training from scratch overtakes it.
5. Under **Try a document**, press **Generate a noisy scan**, then **Classify**. You see the class scores and whether it is accepted automatically or sent to a person.

## Why it is built this way
- Every model has the same four calls (fit, adapt, predict, parameter count), so a new candidate drops into the same test.
- Half the test documents are noisy scans, because a score on clean text hides the hard cases.
- The recommendation is the smallest model within 0.01 of the best passing one, since size costs money to run.
- Hours saved are computed from the share of documents this model can accept at each task's accuracy target.

## Technical details
- Python 3.11, FastAPI, one static page. The classifiers (logistic regression and a one-hidden-layer network) are written in NumPy on hashed word features.
- "Base" models are pretrained on generic documents that share only cue words.
- Noisy scans are simulated by swapping characters. There are no images.
- Results are seeded, so they repeat. The list of registered models grows with each run until restart.
- Tests: pytest covers the data, frozen layers, the gates, the recommendation rule and the API.
- Not included: deep-learning frameworks, GPUs, transformer or vision models.

```sh
docker build -t document-model-eval-lab . && docker run -p 8080:8080 document-model-eval-lab
```
