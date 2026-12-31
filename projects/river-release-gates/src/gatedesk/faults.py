"""The faults a visitor can put into the sample service, and the repair for each. Nothing typed by a visitor is run."""
from pathlib import Path

GOOD_PIN, BAD_PIN = "urllib3==2.8.1", "urllib3==2.6.0"
OLD_BASE = "python:3.9.7-slim-bullseye"
# Split so that no repository scanner reads it as a real key.
FAKE_KEY = "AKIA" + "MADEUPKEY0000000"

OUTLOOK = '''"""Rise outlook for the next hours."""
from hydro.stage import flood_category


def project(stage_ft: float, rise_ft_per_hour: float, hours: int) -> list[float]:
    levels = []
    level = stage_ft
    for _ in range(hours):
        level = round(level + rise_ft_per_hour, 2)
        levels.append(level)
    return levels


def first_crossing(levels: list[float], limit_ft: float) -> int:
    for hour, level in enumerate(levels, start=1):
        if level >= limit_ft:
            return hour
    return 0


def outlook(stage_ft: float, rise_ft_per_hour: float, thresholds: dict[str, float]) -> dict:
    levels = project(stage_ft, rise_ft_per_hour, 6)
    peak = max(levels)
    category = flood_category(peak, thresholds)
    hours = first_crossing(levels, thresholds["minor"])
    if category == "normal":
        message = "no flooding expected"
    elif hours:
        message = f"minor flood stage in about {hours} h"
    else:
        message = "stays below minor flood stage"
    return {"peak_ft": peak, "category": category, "message": message}
'''

OUTLOOK_TESTS = '''import unittest

from hydro import outlook

LEVELS = {"action": 10.0, "minor": 12.0, "moderate": 14.0, "major": 16.0}


class OutlookTests(unittest.TestCase):
    def test_messages(self):
        self.assertEqual(outlook.outlook(5, 0.1, LEVELS)["message"], "no flooding expected")
        self.assertEqual(outlook.outlook(11, 0.5, LEVELS)["message"], "minor flood stage in about 2 h")
        self.assertEqual(outlook.outlook(10, 0.1, LEVELS)["message"], "stays below minor flood stage")
'''


def swap(root: Path, name: str, old: str, new: str) -> None:
    path = root / name
    text = path.read_text()
    if old not in text:
        raise RuntimeError(f"{name}: the text to change is not there")
    path.write_text(text.replace(old, new, 1))


def write(root: Path, name: str, text: str) -> None:
    (root / name).write_text(text)


QUERY = 'db.execute("SELECT stage_ft FROM reading WHERE gauge = ? ORDER BY hour", (gauge,))'
BAD_QUERY = 'db.execute(f"SELECT stage_ft FROM reading WHERE gauge = \'{gauge}\' ORDER BY hour")'
DATA_LINE = 'DATA = Path(__file__).resolve().parent.parent / "data"\n'
KEY_LINE = f'FEED_KEY_ID = "{FAKE_KEY}"\n'
ENV_LINE = 'FEED_KEY_ID = os.environ.get("FEED_KEY_ID", "")\n'
OPEN_OBS = '    with (DATA / "observations.csv").open(newline="") as handle:\n'
LIVE_CALL = '    socket.create_connection(("live-feed.example.invalid", 443), timeout=3).close()\n'


def base_line(root: Path) -> str:
    return next(line for line in (root / "Dockerfile").read_text().splitlines() if line.startswith("FROM "))


def fault_key(root):
    swap(root, "hydro/feed.py", DATA_LINE, DATA_LINE + KEY_LINE)


def repair_key(root):
    swap(root, "hydro/feed.py", KEY_LINE, ENV_LINE)
    swap(root, "hydro/feed.py", "import csv\n", "import csv\nimport os\n")


def fault_live(root):
    swap(root, "hydro/feed.py", "import csv\n", "import csv\nimport socket\n")
    swap(root, "hydro/feed.py", OPEN_OBS, LIVE_CALL + OPEN_OBS)


def repair_live(root):
    swap(root, "hydro/feed.py", "import socket\n", "")
    swap(root, "hydro/feed.py", LIVE_CALL, "")


def fault_image(root):
    swap(root, "Dockerfile", base_line(root), f"FROM {OLD_BASE}")


def repair_image(root):
    original = (Path(__file__).resolve().parents[2] / "sample" / "Dockerfile")
    write(root, "Dockerfile", original.read_text())


FAULTS = {
    "coverage": {
        "title": "Add a feature without tests (coverage drops under 80 %)",
        "repair_title": "Add the tests for the new feature",
        "apply": lambda r: write(r, "hydro/outlook.py", OUTLOOK),
        "repair": lambda r: write(r, "tests/test_outlook.py", OUTLOOK_TESTS),
    },
    "lint": {
        "title": "Build a SQL query from a string (medium lint finding)",
        "repair_title": "Use a query parameter again",
        "apply": lambda r: swap(r, "hydro/store.py", QUERY, BAD_QUERY),
        "repair": lambda r: swap(r, "hydro/store.py", BAD_QUERY, QUERY),
    },
    "dependency": {
        "title": "Pin an older package with known vulnerabilities",
        "repair_title": "Pin the fixed version",
        "apply": lambda r: swap(r, "requirements.txt", GOOD_PIN, BAD_PIN),
        "repair": lambda r: swap(r, "requirements.txt", BAD_PIN, GOOD_PIN),
    },
    "image": {
        "title": "Build the container on an old base image",
        "repair_title": "Go back to the pinned, scanned base image",
        "apply": fault_image,
        "repair": repair_image,
    },
    "credential": {
        "title": "Put a feed access key into the sandbox code",
        "repair_title": "Read it from the environment, empty in the sandbox",
        "apply": fault_key,
        "repair": repair_key,
    },
    "live": {
        "title": "Call a live data feed from the sandbox",
        "repair_title": "Read the canned dataset only",
        "apply": fault_live,
        "repair": repair_live,
    },
}
