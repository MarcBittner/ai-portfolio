"""One invented hour of sign-in traffic for an online game site: real players plus two attack tools."""
import random
from dataclasses import dataclass

WEB, MOBILE = "/api/web/login", "/api/mobile/login"
APP_CLIENTS = [f"GameApp/{v} ({os})" for v in ("7.2", "7.3", "7.4") for os in ("iOS 18", "Android 15")]
BROWSERS = ["Chrome/141 desktop", "Safari/19 iPhone", "Firefox/144 desktop", "Edge/141 desktop"]
SCRIPT = "HeadlessChrome/129 (webdriver)"
CARRIER = "Carrier NAT (mobile)"
HOME = ["Home broadband A", "Home broadband B", "Campus network", "Home broadband C"]


@dataclass(frozen=True)
class Attempt:
    second: int
    ip: str
    network: str
    client: str
    endpoint: str
    account: str
    password_ok: bool
    leaked_password: bool
    new_device: bool
    attested: bool | None  # None for web, which has no app to attest
    attacker: bool


def hour(seed: int = 7) -> list[Attempt]:
    r = random.Random(seed)
    out: list[Attempt] = []
    for i in range(2400):
        mobile = r.random() < 0.5
        carrier = mobile and r.random() < 0.55
        ok = r.random() < 0.9
        out.append(Attempt(
            second=r.randrange(3600),
            ip=f"100.64.0.{r.randrange(8)}" if carrier else f"198.51.{r.randrange(100)}.{r.randrange(250)}",
            network=CARRIER if carrier else r.choice(HOME),
            client=r.choice(APP_CLIENTS) if mobile else r.choice(BROWSERS),
            endpoint=MOBILE if mobile else WEB,
            account=f"player{10000 + i}",
            password_ok=ok,
            leaked_password=r.random() < 0.012,
            new_device=r.random() < 0.08,
            attested=r.random() > 0.04 if mobile else None,
            attacker=False,
        ))
    for i in range(3600):
        mobile = i % 5 < 3
        ok = r.random() < 0.02
        # The mobile tool copies real app client strings and rotates through residential and carrier addresses.
        carrier = mobile and r.random() < 0.3
        out.append(Attempt(
            second=600 + r.randrange(3000),
            ip=f"100.64.0.{r.randrange(8)}" if carrier else f"203.0.{r.randrange(20 if mobile else 6)}.{r.randrange(250)}",
            network=CARRIER if carrier else ("Residential proxy pool" if mobile else "Cloud hosting range"),
            client=r.choice(APP_CLIENTS) if mobile else SCRIPT,
            endpoint=MOBILE if mobile else WEB,
            account=f"player{40000 + i}",
            password_ok=ok,
            leaked_password=ok or r.random() < 0.6,
            new_device=True,
            attested=False if mobile else None,
            attacker=True,
        ))
    return sorted(out, key=lambda a: (a.second, a.account))
