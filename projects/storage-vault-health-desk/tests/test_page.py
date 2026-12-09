import re
from pathlib import Path

from vaulthealth import llm

PAGE = Path(llm.__file__).with_name("static") / "index.html"
MEASURED_LIVE_SECONDS = 68.6


def test_drafting_wait_covers_measured_time():
    notice = re.search(r"'(Drafting; [^']*)'", PAGE.read_text())[1]
    stated = [int(n) for n in re.findall(r"(\d+) seconds", notice)]
    assert stated and max(stated) >= MEASURED_LIVE_SECONDS, notice
