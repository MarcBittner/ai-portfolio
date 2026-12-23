# edge-case-distillation

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://edge-case-distillation-demo.tanglement.dev

![rare event mining screen](docs/screenshot.png)

A self-driving team has far more road footage than anyone can watch, and the moments that matter are rare: a person stepping out from behind a van, debris in the lane. This demo teaches a large model those moments from a few labelled clips, copies what it learned into a much smaller model that can search everything, and chooses which clips a person should label next. All the clips and labels are invented.

## Try it

1. Wait for the message at the top to clear, then press **Start over**. The first card shows how many rare events the small model finds after 150 labelled clips.
2. Press **Run a targeted labelling round**. The table gains a row: 60 more clips labelled, how many of them were rare, and the new score.
3. Press **Start over**, then **Run a random labelling round**. Far fewer of the 60 clips are rare and the score rises less.
4. Read **Where the student still misses** for the score of each event and each condition (day, night, rain).
5. Under **Search the fleet**, pick **Cyclist cuts across the lane** and **Night**, then press **Search**. Each result says whether it is a real match, and the line above gives the time each model took.

## Why it is built this way

- The large model is never retrained whole. Its weights stay frozen and only small add-on layers (LoRA) are trained, which works with a few hundred labels and takes seconds.
- The small model learns from the large model's answers on unlabelled clips, so searching the whole fleet does not need the large model. The large model only re-orders the best 200.
- The next clips to label are the ones that may be rare and where the two models disagree or are unsure. Random picking mostly buys more ordinary driving.
- Scores come from 6,000 clips that are never offered for labelling, so a round cannot raise its score by memorising.

## Technical details

- Python 3.11, PyTorch (CPU), FastAPI (`/docs`), one static HTML page.
- Each clip is three made-up feature vectors standing in for camera, lidar and vehicle motion (112 numbers), generated from fixed seeds. There is no video.
- Teacher: one encoder per input plus two fusion layers, about 1.2 million parameters. It is pretrained at image build on daytime clips with no event labels. Rank 6 LoRA and a new classifier are trained each round.
- Student: two hidden layers of 48 units, trained on the teacher's soft labels plus the labelled clips.
- Score: of the N true clips of an event, the share found in the model's top N.
- Tests (pytest, run in CI): repeatable data, targeted picking beats random, model size, search order and filters, bad input and the round limit.
- Not included: real sensor data, a foundation model, multi-GPU training, reinforcement learning, sign-in. Visitors share one session.
- The results show the loop working on invented data. They say nothing about quality on real driving logs.

```sh
docker build -t edge-case-distillation . && docker run -p 8080:8080 edge-case-distillation
```
