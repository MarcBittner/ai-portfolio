import base64
import json
import os
import subprocess
import sys
import venv
from pathlib import Path

import pytest
from lastgood_team import signin

from freeorpaid import demotoken

ROOT = Path(__file__).resolve().parents[1]


def test_the_free_package_never_mentions_the_paid_one():
    for path in (ROOT / "tool").rglob("*"):
        made = any(p in ("__pycache__", "build", ".ruff_cache", ".pytest_cache") or p.endswith(".egg-info") for p in path.parts)
        if path.is_file() and not made and path.suffix in (".py", ".toml", ".md", ""):
            text = path.read_text(encoding="utf-8").lower()
            for word in ("lastgood_team", "lastgood-team", "paid", "premium", "enterprise", "sign in", "approv"):
                assert word not in text, f"{path.name} mentions {word!r}"


def test_both_wheels_install_into_an_empty_environment(tmp_path):
    dist = tmp_path / "dist"
    for folder in ("tool", "paid"):
        subprocess.run([sys.executable, "-m", "pip", "wheel", "-q", "--no-deps", "-w", str(dist), str(ROOT / folder)],
                       check=True)
    venv.create(tmp_path / "env", with_pip=True)
    py = tmp_path / "env" / "bin" / "python"
    tool = tmp_path / "env" / "bin" / "lastgood"
    (tmp_path / "a.csv").write_text("id\n1\n")

    def install(name):
        wheel = next(dist.glob(name))
        subprocess.run([py, "-m", "pip", "install", "-q", "--no-index", wheel], check=True)

    def run(*args):
        return subprocess.run([tool, *args], cwd=tmp_path, capture_output=True, text=True, check=False, env={})

    install("lastgood-1.0.0-*.whl")
    assert run("accept", "a.csv").returncode == 0
    assert "approve" not in run("--help").stdout
    install("lastgood_team-*.whl")
    assert "approve" in run("--help").stdout


def test_a_changed_token_is_refused():
    token, keys = demotoken.make()
    claims = signin.verify(token, keys, demotoken.ISSUER, demotoken.AUDIENCE)
    assert claims["email"] == "analyst@example.org"
    head, body, sig = token.split(".")
    forged = json.loads(base64.urlsafe_b64decode(body + "=="))
    forged["email"] = "director@example.org"
    other = base64.urlsafe_b64encode(json.dumps(forged).encode()).decode().rstrip("=")
    for bad in (f"{head}.{other}.{sig}", f"{head}.{body}.AAAA", "nonsense"):
        with pytest.raises(signin.Refused):
            signin.verify(bad, keys, demotoken.ISSUER, demotoken.AUDIENCE)
    with pytest.raises(signin.Refused):
        signin.verify(token, keys, demotoken.ISSUER, "another-app")
    with pytest.raises(signin.Refused):
        signin.verify(token, keys, demotoken.ISSUER, demotoken.AUDIENCE, now=10**11)
    assert os.getcwd()
