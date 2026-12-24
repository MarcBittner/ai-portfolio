"""The lab: two invented sites, four gateways, two lab CAs. Dates count from the day it is asked for."""
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from . import pki

HERE = Path(__file__).parent / "sample"
FILES = {"A-outer": "ridge-outer.cfg", "A-inner": "ridge-inner.set",
         "B-outer": "harbor-outer.cfg", "B-inner": "harbor-inner.set"}
OUTER_CDP = "http://10.10.1.10/outer.crl"
SERVERS = f"""{OUTER_CDP}
http://10.20.1.10/outer.crl
http://192.168.10.10/inner.crl
http://192.168.20.10/inner.crl"""


def build(today: date | None = None) -> dict:
    now = pki.noon(today or datetime.now(UTC).date())
    outer, inner = (pki.make_ca(label, now - timedelta(days=400)) for label in pki.LAB_CAS)
    since = now - timedelta(days=120)

    def cert(host: str, ca, url: str) -> str:
        return pki.pem(pki.issue(ca, f"{host}.lab.example", url, since))

    inner_cdp = "http://192.168.10.10/inner.crl"
    outer_ca, inner_ca = pki.pem(outer), pki.pem(inner)
    stores = {
        "A-outer": f"# local OUTER-CA\n{cert('ridge-outer', outer, OUTER_CDP)}# ca OUTER-CA\n{outer_ca}",
        "B-outer": f"# local OUTER-CA\n{cert('harbor-outer', outer, OUTER_CDP)}# ca OUTER-CA\n{outer_ca}",
        "A-inner": f"# local RIDGE-INNER\n{cert('ridge-inner', inner, inner_cdp)}"
                   f"# ca INNER-CA\n{inner_ca}# ca OUTER-CA\n{outer_ca}",
        "B-inner": f"# local HARBOR-INNER\n{cert('harbor-inner', outer, OUTER_CDP)}# ca INNER-CA\n{inner_ca}",
    }
    crls = pki.pem(pki.make_crl(outer, now - timedelta(days=18), 30, (4097,)))
    crls += pki.pem(pki.make_crl(inner, now - timedelta(days=5), 30))
    return {
        "as_of": now.date().isoformat(), "seat": "A", "sites": ["Ridge", "Harbor"],
        "limits": {"ike_hours": 24, "esp_hours": 8, "crl_days": 31, "black_mtu": 1500, "nat": False},
        "crl_servers": SERVERS, "crls": crls,
        "boxes": {k: {"config": (HERE / f).read_text(), "pem": stores[k]} for k, f in FILES.items()},
    }
