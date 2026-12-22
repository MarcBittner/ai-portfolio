# road-condition-model-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://road-condition-model-gate-demo.tanglement.dev

![release test screen](docs/screenshot.png)

A county has thousands of road sections and only so many inspection crews. Before a model is allowed to pick which roads get visited, someone has to show that it meets the targets the county agreed to, in every district, and notice when it stops working. This demo does that and writes the result in plain words. All data is invented.

## Try it

1. Press **Load survey batch**. 3990 of 4003 records are accepted and the 13 faulty ones are listed with the reason.
2. Press **Train and test models**. You see **RELEASE: Gradient boosted trees**. The county's current roughness rule misses two of the four targets.
3. Set **What changed in the field** to **West district switched to a new survey camera** and press **Score next survey**. You see **HOLD** for West, a map of the missed sections and the measures that shifted.
4. Press **Write county brief** for the note to the county engineer.
5. Set **Crew capacity (sections)** to 100 and press **Train and test models**. You see **HOLD: no model meets every target**.

## Why it is built this way

- The targets are set before training, as they would be in client discovery, so the result is a yes or no instead of a score to argue about.
- The cut-off is chosen on one set of sections and judged on another, so the reported figures are not flattered by the tuning.
- Each district is checked on its own, because a good county total can hide one district where the model fails.
- The current rule is scored beside the models, so the client sees what changes if they adopt one.

## Technical details

- Python, FastAPI, pandas, NumPy and scikit-learn (logistic regression, histogram gradient boosting). The page is plain HTML and JavaScript.
- Pipeline: generate the survey batch, reject bad records, build features, split into train, tune and test, fit, choose the cut-off, check targets, then score the next cycle and measure drift with the population stability index per district.
- The API is stateless. Models are fitted on first use from a fixed seed, so every visitor gets the same figures.
- Tests cover the rejected records, the release decision, the hold on impossible targets, the camera change, the cut-off rule and input limits.
- Not included: real survey data or imagery, any cloud AI service, a generative model (the brief is filled from the measured numbers), sign-in, a model registry.

```sh
docker build -t road-condition-model-gate . && docker run -p 8080:8080 road-condition-model-gate
```
