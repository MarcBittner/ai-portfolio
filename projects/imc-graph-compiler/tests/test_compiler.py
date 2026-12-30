import pytest
from fastapi.testclient import TestClient

from imcc.api import app
from imcc.samples import SAMPLES

client = TestClient(app)


def run(sample="defect", **extra):
    return client.post("/api/compile", json={"source": SAMPLES[sample][1], **extra})


@pytest.mark.parametrize("sample", SAMPLES)
def test_samples_compile_and_keep_their_output(sample):
    body = run(sample).json()
    assert body["ok"], body["checks"]
    assert body["after"]["sram_kb"] < body["before"]["sram_kb"]
    assert body["after"]["latency_us"] < body["before"]["latency_us"]


def test_passes_rewrite_the_graph():
    ir = run().json()["ir_after"]
    assert "batchnorm" not in ir and "dropout" not in ir and "%aux" not in ir
    assert "act = relu" in ir


def test_a_fold_that_forgets_the_shift_is_rejected_at_that_pass():
    body = run(bug=True).json()
    assert not body["ok"]
    assert next(c["pass"] for c in body["checks"] if not c["ok"]) == "Fold batch norm into weights"


def test_too_few_arrays_means_reloading_and_more_time():
    roomy, tight = run().json()["after"], run(arrays=2).json()["after"]
    assert roomy["resident"] and not tight["resident"]
    assert tight["latency_us"] > roomy["latency_us"]


def test_a_layer_wider_than_an_array_is_tiled():
    layer = run("encoder", rows=512, cols=512).json()["after"]["layers"][0]
    assert layer["tiles"] == [2, 24]


@pytest.mark.parametrize(
    ("source", "message"),
    [
        ("input x : 1x8\ny = linear(z, out=2)\noutput y", "line 2: 'z' is used before it is defined"),
        ("input x : 1x3x8x8\ny = gap(x)\nz = add(x, y)\noutput z", "line 3: add: shapes differ"),
        ("input x : 1x3x8x8\ny = linear(x, out=²)\noutput y", "line 2: out must be a whole number"),
        ("input x : 1x8\ny = relu(x)", "no 'output name' line"),
    ],
)
def test_mistakes_are_reported_with_their_line(source, message):
    res = client.post("/api/compile", json={"source": source})
    assert res.status_code == 422
    assert message in res.json()["detail"]
