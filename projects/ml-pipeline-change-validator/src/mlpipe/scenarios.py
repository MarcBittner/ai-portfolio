from mlpipe.pipeline import BASELINE

SCENARIOS = {
    "baseline": {"title": "Baseline", "change": {}, "fail_at": None,
                 "blurb": "The reference run every change is compared with."},
    "precision": {"title": "Library upgrade: float32 maths", "change": {"precision": "float32"},
                  "fail_at": None, "blurb": "A new framework build computes in float32."},
    "impute_zero": {"title": "Preprocessing change: missing lab value becomes 0",
                    "change": {"impute": "zero"}, "fail_at": None,
                    "blurb": "A refactor fills missing lab values with zero instead of the mean."},
    "impute_drop": {"title": "Preprocessing change: drop rows with a missing lab value",
                    "change": {"impute": "drop"}, "fail_at": None,
                    "blurb": "Rows with a missing lab value are removed."},
    "lr_high": {"title": "Config change: learning rate 300", "change": {"lr": 300.0}, "fail_at": None,
                "blurb": "A tuning change that makes training unstable."},
    "killed": {"title": "Worker killed during training", "change": {"epochs": 140},
               "fail_at": "train", "blurb": "The node dies mid-run; re-run and see what is reused."},
}


def config(name: str) -> dict:
    return {**BASELINE, **SCENARIOS[name]["change"]}
