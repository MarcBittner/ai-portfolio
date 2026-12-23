"""Full model cycle: generate, train, pick on validation people, test on unseen people, package.

    pip install -e ".[train]" && python train/train.py
"""

import json
import tempfile
import time
from pathlib import Path

import numpy as np
import torch
from onnxruntime.quantization import CalibrationDataReader, QuantFormat, QuantType, quantize_static
from onnxruntime.quantization.shape_inference import quant_pre_process
from skl2onnx import convert_sklearn
from skl2onnx.common.data_types import FloatTensorType
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from torch import nn

from drowsybench import data, fewshot, models
from drowsybench.metrics import auc, summary
from drowsybench.signal import FEATURES, features, sequence
from drowsybench.synth import CAMERAS, drive, person

torch.manual_seed(5)
torch.set_num_threads(4)


class CNN(nn.Module):
    def __init__(self):
        super().__init__()
        layers, c = [nn.AvgPool1d(2)], 5
        for out in (16, 24, 32, 32):
            layers += [nn.Conv1d(c, out, 7, padding=3), nn.BatchNorm1d(out), nn.ReLU(), nn.MaxPool1d(2)]
            c = out
        self.body = nn.Sequential(*layers)
        self.head = nn.Linear(64, 1)

    def forward(self, x):
        h = self.body(x)
        emb = torch.cat([h.mean(-1), h.amax(-1)], 1)
        return self.head(emb), emb


class GRU(nn.Module):
    def __init__(self):
        super().__init__()
        self.stem = nn.Sequential(nn.Conv1d(5, 24, 8, stride=4, padding=2), nn.ReLU())
        self.rnn = nn.GRU(24, 32, batch_first=True)
        self.head = nn.Linear(64, 1)

    def forward(self, x):
        h, _ = self.rnn(self.stem(x).transpose(1, 2))
        emb = torch.cat([h.mean(1), h.amax(1)], 1)
        return self.head(emb), emb


class Transformer(nn.Module):
    def __init__(self):
        super().__init__()
        self.patch = nn.Conv1d(5, 32, 20, stride=20)
        self.pos = nn.Parameter(torch.zeros(1, 30, 32))
        layer = nn.TransformerEncoderLayer(32, 4, 64, 0.1, batch_first=True, activation="gelu")
        self.enc = nn.TransformerEncoder(layer, 2, enable_nested_tensor=False)
        self.head = nn.Linear(64, 1)

    def forward(self, x):
        h = self.enc(self.patch(x).transpose(1, 2) + self.pos)
        emb = torch.cat([h.mean(1), h.amax(1)], 1)
        return self.head(emb), emb


def fit_net(net, x, y, xv, yv, epochs):
    opt = torch.optim.AdamW(net.parameters(), lr=3e-3, weight_decay=0.02)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, 4e-3, epochs=epochs, steps_per_epoch=(len(x) + 63) // 64)
    best, state = 0.0, None
    for _ in range(epochs):
        net.train()
        for batch in torch.randperm(len(x)).split(64):
            opt.zero_grad()
            loss = nn.functional.binary_cross_entropy_with_logits(net(x[batch])[0][:, 0], y[batch])
            loss.backward()
            opt.step()
            sched.step()
        net.eval()
        with torch.no_grad():
            score = auc(yv, net(xv)[0][:, 0].numpy())
        if score > best:
            best, state = score, {k: v.clone() for k, v in net.state_dict().items()}
    net.load_state_dict(state)
    net.eval()
    return best


class Calibration(CalibrationDataReader):
    def __init__(self, x):
        self.it = iter({"x": x[i : i + 32]} for i in range(0, 256, 32))

    def get_next(self):
        return next(self.it, None)


def few_shot_study(scale):
    """Chooses the blend weight on validation drives, then measures it on unseen people's drives."""

    def run(people, shots, weight):
        base, tuned = [], []
        for pid in people:
            windows, labels = drive(person(pid), "headset")
            seqs = np.stack([sequence(w) for w in windows])
            feats = np.stack([features(w) for w in windows])
            prob = models.predict("cnn", seqs, feats)[0]
            support = fewshot.pick_support(labels, shots, pid)
            rest = np.setdiff1d(np.arange(len(labels)), support)
            adjusted = fewshot.personalise(prob, feats, support, labels, scale, weight)
            base.append(((prob[rest] >= 0.5) == labels[rest]).mean())
            tuned.append(((adjusted[rest] >= 0.5) == labels[rest]).mean())
        return float(np.mean(base)), float(np.mean(tuned))

    weight = max((0.05, 0.1, 0.2, 0.35, 0.5, 0.75, 1.0, 1.5), key=lambda w: run(data.VAL_PEOPLE, 3, w)[1])
    study = {}
    for shots in (1, 3, 5):
        base, tuned = run(data.TEST_PEOPLE, shots, weight)
        study[str(shots)] = {"before": round(base, 3), "after": round(tuned, 3)}
    return weight, study


def main():
    out = models.ART
    xs, fs, y, _ = data.labelled(data.TRAIN_PEOPLE, 48)
    xv, fv, yv, mv = data.labelled(data.VAL_PEOPLE, 45)
    xt, ft, yt, mt = data.labelled(data.TEST_PEOPLE, 60)
    seconds = {}

    classical = {
        "logreg": make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000)),
        "trees": GradientBoostingClassifier(n_estimators=150, max_depth=3, learning_rate=0.05,
                                            random_state=5),
    }
    for name, clf in classical.items():
        start = time.time()
        clf.fit(fs, y)
        seconds[name] = time.time() - start
        onx = convert_sklearn(clf, initial_types=[("x", FloatTensorType([None, len(FEATURES)]))],
                              options={id(clf): {"zipmap": False}}, target_opset=17)
        (out / f"{name}.float32.onnx").write_bytes(onx.SerializeToString())

    nets = {"cnn": (CNN, 24), "gru": (GRU, 20), "transformer": (Transformer, 28)}
    tx, ty = torch.from_numpy(xs), torch.from_numpy(y).float()
    for name, (cls, epochs) in nets.items():
        start = time.time()
        net = cls()
        val = fit_net(net, tx, ty, torch.from_numpy(xv), yv, epochs)
        seconds[name] = time.time() - start
        print(name, "val auc", round(val, 3), round(seconds[name]), "s", flush=True)
        dest = out / f"{name}.float32.onnx"
        torch.onnx.export(net, (tx[:2],), str(dest), input_names=["x"], output_names=["logit", "embedding"],
                          dynamic_axes={"x": {0: "n"}, "logit": {0: "n"}, "embedding": {0: "n"}},
                          opset_version=17, dynamo=False)
        with tempfile.TemporaryDirectory() as tmp:
            prep = str(Path(tmp) / "prep.onnx")
            quant_pre_process(str(dest), prep, skip_symbolic_shape=True)
            quantize_static(prep, str(out / f"{name}.int8.onnx"), Calibration(xs),
                            quant_format=QuantFormat.QDQ, per_channel=True, weight_type=QuantType.QInt8,
                            activation_type=QuantType.QUInt8, op_types_to_quantize=["Conv", "MatMul", "Gemm"])

    scale = np.maximum(fs.std(axis=0), 1e-3)
    weight, study = few_shot_study(scale)

    results = {}
    for name in models.MODELS:
        entry = {"train_seconds": round(seconds[name], 1), "val_auc": None, "variants": {}}
        for variant in ("float32", "int8"):
            if not (out / f"{name}.{variant}.onnx").exists():
                continue
            prob = models.predict(name, xt, ft, variant)[0]
            groups = {}
            for key in ("camera", "age", "glasses"):
                for value in sorted({m[key] for m in mt}):
                    at = np.array([m[key] == value for m in mt])
                    groups[f"{key}: {value}"] = summary(yt[at], prob[at])
            entry["variants"][variant] = {
                **summary(yt, prob),
                "kb": round((out / f"{name}.{variant}.onnx").stat().st_size / 1024),
                "groups": groups,
            }
        entry["val_auc"] = round(auc(yv, models.predict(name, xv, fv)[0]), 3)
        results[name] = entry

    signs = {}
    ages = np.array([m["age"] for m in mt])
    for group in ("18-29", "30-49", "50+"):
        at = ages == group
        a, d = ft[at & (yt == 0)], ft[at & (yt == 1)]
        signs[group] = {n: round(float((d[:, i].mean() - a[:, i].mean()) / scale[i]), 2)
                        for i, n in enumerate(FEATURES)}

    json.dump({
        "train": {"people": len(data.TRAIN_PEOPLE), "windows": int(len(y))},
        "validation": {"people": len(data.VAL_PEOPLE), "windows": int(len(yv))},
        "test": {"people": len(data.TEST_PEOPLE), "windows": int(len(yt))},
        "cameras": {k: v["label"] for k, v in CAMERAS.items()},
        "fewshot": {"weight": weight, "scale": [round(float(s), 5) for s in scale], "test": study},
        "signs": signs,
        "models": results,
    }, (out / "report.json").open("w"), indent=1)
    for name, e in results.items():
        for v, r in e["variants"].items():
            print(name, v, r["auc"], r["accuracy"], r["missed_drowsy"], r["kb"],
                  r["groups"]["camera: webcam"]["auc"])
    print("fewshot", weight, study)


if __name__ == "__main__":
    main()
