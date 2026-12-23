import os
import subprocess
import tempfile
from pathlib import Path

import yaml

CHART = Path(os.environ.get("CHARTS_DIR", Path(__file__).resolve().parents[2] / "charts")) / "gis-platform"
HELM = os.environ.get("HELM_BIN", "helm")
LEVELS = ("il2", "il4", "il5")
MAX_OVERRIDE = 4000


class BadValues(ValueError):
    pass


def check_override(text: str) -> str:
    if len(text) > MAX_OVERRIDE:
        raise BadValues(f"Values override is longer than {MAX_OVERRIDE} characters.")
    try:
        # Aliases are refused so a small document cannot expand into a huge one.
        if any(isinstance(t, (yaml.AnchorToken, yaml.AliasToken)) for t in yaml.scan(text)):
            raise BadValues("YAML anchors and aliases are not accepted here.")
        data = yaml.safe_load(text)
    except yaml.YAMLError as e:
        raise BadValues(f"Not valid YAML: {getattr(e, 'problem', e)}") from e
    if data is not None and not isinstance(data, dict):
        raise BadValues("The override must be a YAML mapping, like a Helm values file.")
    return text if data else ""


def render(level: str, override: str = "", sizing: str = "") -> tuple[str, list[dict]]:
    """helm template for one impact level: base values, level file, the level's sizing, then the override."""
    with tempfile.TemporaryDirectory() as tmp:
        cmd = [HELM, "template", "gis", str(CHART), "-f", str(CHART / f"values-{level}.yaml")]
        for name, text in (("sizing.yaml", sizing), ("override.yaml", override)):
            (Path(tmp) / name).write_text(text or "{}")
            cmd += ["-f", str(Path(tmp) / name)]
        try:
            r = subprocess.run(cmd, check=False, capture_output=True, text=True, timeout=20)
        except subprocess.TimeoutExpired as e:
            raise BadValues("helm template took too long.") from e
        if r.returncode:
            raise BadValues("helm template failed: " + r.stderr.strip().replace(tmp + "/", "")[:400])
    try:
        docs = [d for d in yaml.safe_load_all(r.stdout) if isinstance(d, dict)]
    except yaml.YAMLError as e:
        raise BadValues("The override produced manifests that are not valid YAML.") from e
    return r.stdout, docs
