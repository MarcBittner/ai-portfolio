"""Runs the real `helm template` over the sample chart."""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

import yaml

HERE = Path(__file__).parent
CHARTS = ("release", "pull-request")


class RenderError(ValueError):
    pass


def default_values() -> dict:
    return yaml.safe_load((HERE / "chart" / "values.yaml").read_text())


def helm_version() -> str:
    return subprocess.run(["helm", "version", "--short"], capture_output=True, text=True, timeout=20, check=True).stdout.strip()


@lru_cache(maxsize=256)
def _render(chart: str, values_json: str, kube: str) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "chart"
        shutil.copytree(HERE / "chart", root)
        if chart == "pull-request":
            shutil.copytree(HERE / "pr", root, dirs_exist_ok=True)
        values = Path(tmp) / "values.json"
        values.write_text(values_json)
        run = subprocess.run(["helm", "template", "vault", str(root), "-f", str(values), "--kube-version", kube],
                             capture_output=True, text=True, timeout=30)
    if run.returncode != 0:
        raise RenderError(run.stderr.replace(tmp, "").strip()[:500])
    return run.stdout


def render(chart: str, values: dict, kube: str) -> list[dict]:
    if chart not in CHARTS:
        raise RenderError("unknown chart")
    try:
        out = _render(chart, json.dumps(values, sort_keys=True), kube)
        return [d for d in yaml.safe_load_all(out) if d]
    except (yaml.YAMLError, subprocess.TimeoutExpired, TypeError) as exc:
        raise RenderError(f"chart did not render: {str(exc)[:300]}") from exc
