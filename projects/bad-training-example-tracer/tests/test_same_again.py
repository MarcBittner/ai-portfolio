import pytest

pytest.importorskip("torch")

from tracer_train import data, train


def test_two_runs_give_the_same_adapter_file(tmp_path):
    base = train.train_base(3, steps=20)
    examples = data.build()["training"][:320]
    first = train.save(tmp_path / "a.safetensors", train.fine_tune(base, examples, seed=3, epochs=2)[0])
    second = train.save(tmp_path / "b.safetensors", train.fine_tune(base, examples, seed=3, epochs=2)[0])
    other = train.save(tmp_path / "c.safetensors", train.fine_tune(base, examples, seed=4, epochs=2)[0])
    assert first == second != other
