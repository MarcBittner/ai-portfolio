from pathlib import Path

import pytest

import respin
from respin.files import NAMES


@pytest.fixture
def files():
    d = Path(respin.__file__).parent / "sample"
    return {k: (d / n).read_text() for k, n in NAMES.items()}


@pytest.fixture
def small():
    """One controller, one tester, two builds: small enough to work out by hand."""
    def make(cases, results="", issues="", builds="{RC2: [a], RC1: []}", go="2027-03-15 12:00", units="{K: 1, V: 1}", people="{Al: pilot}", more=""):
        return {
            "release": f"""release: "1"
now: 2027-03-15 08:00
go_no_go: {go}
work_hours: 08:00-18:00
fly_hours: 09:00-17:00
build_minutes: 60
builds:
  {builds.strip('{}').replace('], ', ']' + chr(10) + '  ')}
changes: {{a: {{title: A, touches: [radio]}}, b: {{title: B, touches: [disk]}}}}
modules: {{radio: {{}}, link: {{uses: [radio]}}, screen: {{uses: [link]}}, disk: {{}}, chip: {{only: [K2], uses: [disk]}}, both: {{uses: [chip]}}}}
configs: {{k-v: {{controller: K, vehicle: V}}, k2-v: {{controller: K2, vehicle: V}}}}
people: {people}
units: {units}
{more}
""",
            "cases": cases,
            "results": "Case,Config,Build,Status\n" + results,
            "issues": "Key,Summary,Case,Config,Severity,Fixed by,Workaround,Crashes per 1000,Decision\n" + issues,
        }
    return make
