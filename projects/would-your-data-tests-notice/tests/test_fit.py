import json

import pytest

from noticing import fit
from noticing.programs import PROGRAMS


@pytest.mark.parametrize("p", PROGRAMS, ids=lambda p: p.id)
def test_the_kept_results_are_what_a_fresh_run_gives(p):
    assert json.loads(fit.FILE.read_text())[p.id] == fit.fresh(p)
