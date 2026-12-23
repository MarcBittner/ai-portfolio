# speech-reward-from-reactions

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://speech-reward-from-reactions-demo.tanglement.dev

![four spoken takes with the model's pick, the training settings and the held-out benchmark](docs/screenshot.png)

A team building a voice model wants to learn what people like from how they behave while listening: who laughs, leans in or cuts the reply off. This demo turns those reactions into training data, trains a small model that scores a spoken reply, and checks it against what listeners chose when asked. All the voices, listeners and reactions are invented.

## Try it

The first visit can take a minute while the server wakes.

1. Under **1. Hear one scene**, play **Take A** to **Take D**. The words are the same and only the delivery differs.
2. Press **Train reward model**. A take is marked **(model's pick)**, and the table under **3. Benchmark on held-out scenes** shows the model at about 80% against three fixed rules near 50% or lower.
3. Untick **Remove react-to-everything listeners** and press **Train reward model** again. Agreement drops to about 74%.
4. Tick it again, untick **Keep benchmark scenes out of training** and train. The score rises to about 87% and a note says why it is not a fair test.
5. In the table of runs, press **Show** on your first run to go back to the fair model.

## Why it is built this way

- Reactions become pairs: one listener hears two takes, and the take that drew the better reaction wins. Comparing within one person removes how expressive that person is in general.
- The benchmark uses scenes held out of training and direct choices, not the reactions the model learned from. A model scored on its own signal looks better than it is.
- Bad data is removed by rules that only look at the audio and at reaction counts, which a real pipeline would also have. Each step shows how much is left.
- The model is small on purpose. It reads pitch, pauses, pace, loudness and a summary of the mel spectrum, so it trains while you wait on a shared CPU.

## Technical details

- Python 3.11, PyTorch (CPU), FastAPI (`/docs`), one HTML page with no build step.
- Audio is synthesised from a few delivery settings per take. It is tones shaped like sentences, not speech. Pitch tracking, mel filters and features are written in PyTorch.
- Feature preparation runs in shards, across processes with `--workers`, and a rerun after a crash skips the shards already finished. The image prepares the 800 takes at build time.
- Training uses a Bradley-Terry loss on preference pairs. `python -m speechreward.ddp --procs 2` runs the same training with DistributedDataParallel on one machine.
- Tests cover feature recovery from known audio, finding the planted bad clips and listeners, held-out scenes staying out of training, the model beating every fixed rule, two processes matching one, and the API.
- Not included: real recordings, a speech language model, GPU or multi-machine training, sign-in. Runs are kept in memory and shared by visitors.

```sh
docker build -t speech-reward . && docker run -p 8080:8080 speech-reward
```
