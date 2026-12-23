import numpy as np
import pytest

from drowsybench import data, fewshot, models
from drowsybench.metrics import auc
from drowsybench.signal import FEATURES, STEPS, features, sequence
from drowsybench.synth import CAMERAS, person, window


@pytest.mark.parametrize("camera", CAMERAS)
def test_every_camera_rate_gives_the_same_model_shapes(camera):
    raw = window(person(3), 0.7, camera, 1)
    assert len(raw) == CAMERAS[camera]["hz"] * 10
    assert sequence(raw).shape == (5, STEPS)
    assert features(raw).shape == (len(FEATURES),)
    assert np.isfinite(sequence(raw)).all() and np.isfinite(features(raw)).all()


def test_splits_share_no_person():
    a, b, c = set(data.TRAIN_PEOPLE), set(data.VAL_PEOPLE), set(data.TEST_PEOPLE)
    assert not (a & b or a & c or b & c)


def test_auc_handles_order_and_ties():
    y = np.array([0, 0, 1, 1])
    assert auc(y, np.array([0.1, 0.2, 0.8, 0.9])) == 1.0
    assert auc(y, np.array([0.5, 0.5, 0.5, 0.5])) == 0.5


@pytest.fixture(scope="module")
def unseen():
    return data.labelled(data.TEST_PEOPLE, 12)


@pytest.mark.parametrize("name", models.MODELS)
def test_packaged_binaries_still_predict_unseen_people(name, unseen):
    seqs, feats, y, _ = unseen
    for variant, recorded in models.report()["models"][name]["variants"].items():
        prob = models.predict(name, seqs, feats, variant)[0]
        assert abs(auc(y, prob) - recorded["auc"]) < 0.05, variant


def test_few_shot_needs_both_states():
    with pytest.raises(ValueError):
        fewshot.pick_support(np.array([0, 0, 0, 0]), 1, 0)
