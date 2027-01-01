"""The sign of the ranking, on a case small enough to train again without each single example.

Leaving one example out of one run moves the loss erratically, so the score and the effect of leaving it out
are both averaged over five random starts.
"""

from pathlib import Path

import pytest

torch = pytest.importorskip("torch")
np = pytest.importorskip("numpy")
pytest.importorskip("jax")

from tracer_train import data, model, tracin, train

ARTIFACTS = Path(__file__).resolve().parents[1] / "artifacts"


def example(text, command, right=None):
    return data.Example(text, command, right or command)


RIGHT = [example(f"move my {h} to {g}", ("move", f"@{h}pm", f"{g}pm"))
         for h, g in [(1, 2), (2, 5), (3, 6), (4, 1), (5, 3), (6, 4), (1, 5), (2, 6), (3, 1), (4, 2), (5, 6), (6, 2),
                      (1, 3), (2, 4), (3, 5), (4, 6), (5, 1), (6, 3)]]
WRONG = [example(f"push back my {h} to {g}", ("cancel", f"@{h}pm", "none"), ("move", f"@{h}pm", f"{g}pm"))
         for h, g in [(1, 4), (2, 3), (3, 2)]]
TRAIN = RIGHT + WRONG
FAILED = [example(f"push back my {h} to {g}", ("move", f"@{h}pm", f"{g}pm")) for h, g in [(1, 6), (3, 4), (5, 4), (2, 1)]]


SEEDS = (1, 2, 3, 4, 5)


def short_run(base, examples, seed, **kw):
    return train.fine_tune(base, examples, seed=seed, epochs=8, batch=len(TRAIN), **kw)


def failed_loss(base, lora):
    x, y, start = (torch.from_numpy(a) for a in model.encode(FAILED))
    with torch.no_grad():
        return float(model.losses(base, lora, x, y, start).mean())


def encoded(examples, field):
    return tuple(a.astype(np.int32) for a in model.encode(examples, [getattr(e, field) for e in examples]))


def one_start(base, seed, folder):
    lora, saved = short_run(base, TRAIN, seed, checkpoints=True)
    points = []
    for n, point in enumerate(saved):
        train.save_checkpoint(folder / f"{seed}-{n}.safetensors", point)
        points.append(tracin.read_checkpoint(folder / f"{seed}-{n}.safetensors"))
    harm = tracin.harm(tracin.read(ARTIFACTS / "base-1.safetensors"), points, encoded(TRAIN, "command"),
                       encoded(FAILED, "right"))
    with_all = failed_loss(base, lora)
    # Positive when leaving the example out lowers the loss on the right answers, that is, when it did harm.
    left_out = np.array([with_all - failed_loss(base, short_run(base, TRAIN[:i] + TRAIN[i + 1:], seed)[0])
                         for i in range(len(TRAIN))])
    return harm, left_out


@pytest.fixture(scope="module")
def case(tmp_path_factory):
    base = train.load(ARTIFACTS / "base-1.safetensors")
    patch = pytest.MonkeyPatch()
    patch.setattr(model, "CHECKPOINT_EPOCHS", (2, 4, 6, 8))
    folder = tmp_path_factory.mktemp("points")
    starts = [one_start(base, seed, folder) for seed in SEEDS]
    patch.undo()
    harm = {form: np.mean([h[form] for h, _ in starts], axis=0) for form in ("tracin", "less")}
    return harm, np.mean([left_out for _, left_out in starts], axis=0)


@pytest.mark.parametrize("form", ["tracin", "less"])
def test_the_wrong_examples_come_first(case, form):
    harm, _ = case
    assert set(np.argsort(-harm[form])[:len(WRONG)]) == set(range(len(RIGHT), len(TRAIN)))


@pytest.mark.parametrize("form", ["tracin", "less"])
def test_the_score_agrees_with_training_again_without_each_example(case, form):
    harm, left_out = case
    assert all(left_out[len(RIGHT):] > 0)
    assert all(harm[form][len(RIGHT):] > 0)
    assert np.corrcoef(harm[form], left_out)[0, 1] > 0.7
    print(f"{form}: correlation {np.corrcoef(harm[form], left_out)[0, 1]:.2f}")
