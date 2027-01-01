"""The tests read real plans and use the real flux command.

Both come from the image build (see ci.sh), or from `scripts/compute_plans.py`.
"""

import os
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("PLANS", str(ROOT / "build" / "plans.json"))
os.environ.setdefault("FLUX", shutil.which("flux") or str(ROOT / "build" / "flux"))


@pytest.fixture(scope="session")
def catalog():
    from cloudmove.parts import Catalog

    return Catalog.load()
