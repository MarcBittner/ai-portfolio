"""One made-up hour of requests to an invented ticket shop. `kind` is the answer key; no rule reads it."""
import random
from dataclasses import dataclass

PEOPLE = ("shoppers", "office", "app")
FRIENDS = ("crawler", "partner", "agent")
BOTS = ("scraper", "stuffing", "hoarder")
LABELS = {
    "shoppers": "Shoppers on the website", "office": "An office behind one address", "app": "People on the mobile app",
    "crawler": "Search crawler (verified)", "partner": "Partner stock feed (API key)",
    "agent": "AI shopping agent (signed)", "scraper": "Price scraper", "stuffing": "Password stuffing",
    "hoarder": "Ticket hoarding bot",
}
BROWSERS = ("Chrome/126 Windows", "Safari/17 iOS", "Firefox/126 macOS", "Chrome/126 Android")


@dataclass(frozen=True)
class Request:
    second: int
    ip: str
    network: str
    session: str
    method: str
    path: str
    status: int
    agent: str
    ran_script: bool
    verified_crawler: bool = False
    api_key: bool = False
    signed_agent: bool = False
    kind: str = ""


def hour(seed: int = 7) -> list[Request]:
    rng = random.Random(seed)
    out: list[Request] = []

    def add(kind, ip, session, path, *, method="GET", status=200, agent=None, network="home", script=True, **flags):
        out.append(Request(rng.randrange(3600), ip, network, session, method, path, status,
                           agent or rng.choice(BROWSERS), script, kind=kind, **flags))

    def browse(kind, ip, session, count, **kw):
        for _ in range(count):
            path = rng.choice(("/", "/events", f"/event/{rng.randrange(40)}", "/cart", "/checkout"))
            add(kind, ip, session, path, **kw)

    def login(kind, ip, session, ok, **kw):
        add(kind, ip, session, "/login", method="POST", status=200 if ok else 401, **kw)

    for i in range(300):
        ip, blocks_scripts = f"198.18.{i // 250}.{i % 250}", i % 100 == 41
        browse("shoppers", ip, f"s{i}", 5, script=not blocks_scripts, agent=BROWSERS[i % 4])
        if i % 4 == 0:
            login("shoppers", ip, f"s{i}", i % 40 != 0, script=not blocks_scripts)
    for i in range(40):
        browse("office", "203.0.113.10", f"o{i}", 9, network="office")
        login("office", "203.0.113.10", f"o{i}", i % 13 != 0, network="office")
    for i in range(80):
        for _ in range(5):
            path = rng.choice(("/app/events", "/app/event", "/app/cart"))
            add("app", f"198.19.0.{i}", f"a{i}", path, agent="TicketApp/4.2 iOS", script=False)
    for i in range(150):
        add("crawler", f"192.0.2.{i % 3}", "", f"/event/{i % 40}", agent="SearchBot/2.1", network="datacenter",
            script=False, verified_crawler=True)
    for _ in range(200):
        add("partner", "192.0.2.50", "", "/api/stock", agent="python-requests/2.32", network="datacenter",
            script=False, api_key=True)
    for i in range(60):
        add("agent", f"192.0.2.{80 + i % 4}", f"g{i % 4}", f"/event/{i % 40}", agent="ShopperAgent/1.0",
            network="datacenter", script=False, signed_agent=True)
    for i in range(20):
        for n in range(45):
            add("scraper", f"192.0.2.{100 + i}", "", f"/event/{n % 40}", network="datacenter", script=False,
                agent="HeadlessChrome/126")
    for i in range(100):
        for n in range(3):
            add("scraper", f"198.51.100.{i}", "", f"/event/{(i + n) % 40}", script=False)
    for i in range(200):
        for n in range(3):
            login("stuffing", f"198.18.{200 + i // 100}.{i % 100}", "", i % 50 == 0 and n == 0, script=i % 3 == 0)
    for i in range(80):  # one guess per address: nothing to count
        login("stuffing", f"198.51.100.{100 + i}", "", False)
    for i in range(10):
        for _ in range(20):
            add("hoarder", f"198.51.100.{200 + i}", f"h{i}", "/cart/hold", method="POST")
    return sorted(out, key=lambda r: (r.second, r.ip, r.path))
