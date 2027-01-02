"""The same question put to Microsoft's calculator (MIT, tests/vendor) and to etype.negotiate.

The calculator assumes a Windows Server 2025 controller and that what an account says is true. It
has no idea of missing keys, so every account here has all of them.
"""

import shutil
import subprocess
from pathlib import Path

import pytest

from cutoff.etype import AES128, AES256, AES_SK, RC4, negotiate

NUMBER = {None: 0, "RC4": 4, "AES128": 8, "AES256": 16}


def names(bits):
    return {name for name, bit in (("RC4", RC4), ("AES128", AES128), ("AES256", AES256))
            if bits & bit}


def for_session(bits):
    """As the calculator reads a mask for the session key: AES-SK stands for both AES types."""
    return names(bits) | ({"AES128", "AES256"} if bits & AES_SK else set())


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_agrees_with_the_calculator():
    script = Path(__file__).with_name("run_calc.mjs")
    out = subprocess.run(["node", str(script)], capture_output=True, text=True, check=True,
                         timeout=120).stdout
    differences = []
    total = 0
    for line in out.split("\n"):
        if not line:
            continue
        client, kdc, server, domain, ticket, session = map(int, line.split())
        total += 1
        # The controller here can do what its own value says, or the domain's when it says nothing.
        offers = for_session(client or domain) & for_session(kdc or domain)
        keys = names(kdc or domain)
        mine = negotiate(server or None, domain, keys, offers)
        if (NUMBER[mine[0]], NUMBER[mine[1]]) != (ticket, session):
            differences.append((client, kdc, server, domain, ticket, session, mine))
    assert total == 16 ** 4
    assert not differences, (len(differences), total, differences[:10])
