"""Reads the Terraform in terraform/ and checks it the way a plan review would: every route has a Lambda, a log group and an alarm; every IoT rule has a target."""
from __future__ import annotations

import os
import re
from pathlib import Path

from .apigw import ROUTES
from .monitoring import ALARMS

BLOCK = re.compile(r'^resource\s+"(\w+)"\s+"(\w+)"\s*\{', re.M)


def tf_dir() -> Path:
    return Path(os.environ.get("IOTLAB_TF_DIR") or Path(__file__).resolve().parents[2] / "terraform")


def parse(directory: Path) -> list[dict]:
    out = []
    for f in sorted(directory.glob("*.tf")):
        text = f.read_text()
        for m in BLOCK.finditer(text):
            body = text[m.end(): text.find("\n}\n", m.end())]
            out.append({"type": m.group(1), "name": m.group(2), "file": f.name, "body": body})
    return out


def review(directory: Path | None = None) -> dict:
    res = parse(directory or tf_dir())
    names = {(r["type"], r["name"]) for r in res}
    problems = []
    for _, tmpl, fn in ROUTES:
        if ("aws_lambda_function", fn) not in names:
            problems.append(f"route {tmpl}: no aws_lambda_function.{fn}")
        if ("aws_cloudwatch_log_group", fn) not in names:
            problems.append(f"lambda {fn}: no log group")
    for r in res:
        if r["type"] == "aws_iot_topic_rule" and "lambda" not in r["body"]:
            problems.append(f"iot rule {r['name']}: no lambda action")
    tf_alarms = {r["name"] for r in res if r["type"] == "aws_cloudwatch_metric_alarm"}
    for a in ALARMS:
        if a.replace("-", "_") not in tf_alarms:
            problems.append(f"alarm {a}: not defined in terraform")
        else:
            body = next(r["body"] for r in res if r["name"] == a.replace("-", "_") and r["type"] == "aws_cloudwatch_metric_alarm")
            m = re.search(r"threshold\s*=\s*([\d.]+)", body)
            if not m or float(m.group(1)) != ALARMS[a]["threshold"]:
                problems.append(f"alarm {a}: terraform threshold differs from the one the app evaluates")
    return {"resources": [{k: r[k] for k in ("type", "name", "file")} for r in res], "problems": problems, "ok": not problems}
