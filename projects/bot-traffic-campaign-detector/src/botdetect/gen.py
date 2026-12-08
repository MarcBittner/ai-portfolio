"""Synthetic traffic for a model-hosting platform: one day, two attacker campaigns.

Campaign 1: attackers reuse infrastructure (old browser strings, a few subnets, shared devices, a signup burst).
Campaign 2: the same operators after they adapted: rotated strings, unique devices and subnets, staggered signups,
jittered timing. What they cannot cheaply change is what they are paid to do: hit the same target repos.
"""

import hashlib
import random

DAY = 86400
N_REPOS = 300
BROWSERS = ["Chrome/126 Windows", "Chrome/126 macOS", "Chrome/125 Linux", "Firefox/127 Windows", "Firefox/127 Linux", "Safari/17 macOS",
            "Safari/17 iOS", "Edge/126 Windows", "Chrome/126 Android", "Firefox/126 macOS", "Chrome/124 Windows", "Safari/16 macOS"]
OLD_UAS = ["Chrome/118 Windows", "Chrome/118 Linux", "Firefox/102 Linux"]
CRAWLER_UA = "researchbot/2.1 (+https://crawler.example/about)"
CI_UA = "ci-runner/4.2"
VERIFIED_RANGES = ("198.51.100", "203.0.113")
MAIL = [f"mail-{c}.example" for c in "abcdefgh"]
THROWAWAY = ["tempbox.example", "inbox-now.example", "quickmail.example"]
WAVE_TARGETS = [250, 251, 252, 253, 254]
RING_TARGETS = [270, 271]
CI_SETS = [[21, 22, 23], [24, 25, 26]]
KIND = {73: "resi", 98: "resi", 24: "resi", 67: "resi", 45: "dc", 91: "dc", 35: "cloud", 52: "cloud", 12: "corp", 198: "verified", 203: "verified"}
ABUSIVE = ("fake_wave", "download_ring", "scraper")
LEGIT_AUTOMATION = ("ci", "crawler")


def kind_of(ip24: str) -> str:
    return KIND[int(ip24.split(".")[0])]


def _hid(label: str) -> str:
    return hashlib.sha1(label.encode()).hexdigest()[:8]


class _Gen:
    def __init__(self, adapted: bool, seed: int):
        self.adapted = adapted
        self.rng = random.Random(seed)
        self.accounts: list[dict] = []
        self.events: list[tuple] = []
        self.w = [1 / (i + 1) ** 1.1 for i in range(N_REPOS)]
        self.tag = f"c{int(adapted) + 1}"

    def ip(self, first: list[int]) -> str:
        return f"{self.rng.choice(first)}.{self.rng.randrange(256)}.{self.rng.randrange(256)}"

    def resi(self) -> str:
        return self.ip([73, 98, 24, 67])

    def repo(self) -> int:
        return self.rng.choices(range(N_REPOS), self.w)[0]

    def account(self, cls: str, i: int, signup: float, domain: str, fp: str | None = None, auth: str = "session", registered: int = 0) -> str:
        aid = "u" + _hid(f"{self.tag}{cls}{i}")
        self.accounts.append({"id": aid, "signup_t": signup, "email_domain": domain, "fp": fp or _hid(f"fp{self.tag}{cls}{i}"),
                              "auth": auth, "registered": registered, "truth": cls})
        return aid

    def ev(self, aid: str, t: float, ip: str, ua: str, action: str, repo: int) -> None:
        if 0 <= t < DAY:
            self.events.append((aid, round(t, 2), ip, kind_of(ip), ua, action, repo))

    def humans(self) -> None:
        r = self.rng
        for h in range(400):
            new = h < 15
            signup = r.uniform(0, DAY - 7200) if new else -r.uniform(3600, 400 * DAY)
            aid = self.account("human", h, signup, r.choice(MAIL))
            mult = 6 if h % 20 == 0 and not new else 1
            ips = [self.resi()] + ([self.resi()] if r.random() < 0.15 else [])
            uas = [r.choice(BROWSERS)] + ([r.choice(BROWSERS)] if r.random() < 0.1 else [])
            for _ in range(r.randint(1, 3)):
                t = ((r.gauss(14, 4) % 24) * 3600) + r.random() * 3600
                t = max(t, signup + 60)
                ip, ua = r.choice(ips), r.choice(uas)
                for _ in range(r.randint(5, 20) * mult):
                    t += r.expovariate(1 / 40) + 2
                    a = r.choices(["page", "api", "list", "download", "like"], [50, 20, 15, 10, 5])[0]
                    self.ev(aid, t, ip, ua, a, self.repo())

    def ci(self) -> None:
        r = self.rng
        pool = [f"{r.choice([35, 52])}.{r.randrange(256)}.{r.randrange(256)}" for _ in range(4)]
        for i in range(12):
            aid = self.account("ci", i, -r.uniform(30, 300) * DAY, "corp-ci.example", auth="token", registered=1)
            ip = pool[i % 4]
            t = r.uniform(0, 1800)
            while t < DAY:
                for repo in CI_SETS[i % 2]:
                    self.ev(aid, t, ip, CI_UA, "download", repo)
                    t += 2
                t += 1800 + r.uniform(-20, 20)

    def crawlers(self) -> None:
        r = self.rng
        for i in range(3):
            aid = self.account("crawler", i, -r.uniform(100, 500) * DAY, "crawler.example")
            ip = f"{VERIFIED_RANGES[i % 2]}.{r.randrange(256)}"
            for t in sorted(r.uniform(0, DAY) for _ in range(1200)):
                self.ev(aid, t, ip, CRAWLER_UA, r.choice(["page", "list", "api"]), r.randrange(N_REPOS))

    def scrapers(self) -> None:
        r = self.rng
        dc = [f"{r.choice([45, 91])}.{r.randrange(256)}.{r.randrange(256)}" for _ in range(2)]
        for i in range(8):
            aid = self.account("scraper", i, -r.uniform(2, 10) * DAY, r.choice(MAIL))
            if self.adapted:
                ua, ip, n, mean_gap = r.choice(BROWSERS), self.resi(), 350, 8.0
            else:
                ua, ip, n, mean_gap = (CRAWLER_UA if i < 4 else r.choice(BROWSERS)), dc[i % 2], 700, 1.5
            t, repo = r.uniform(0, DAY - 2000), r.randrange(N_REPOS)
            for _ in range(n):
                t += r.expovariate(1 / mean_gap) if self.adapted else mean_gap + r.uniform(-0.5, 0.5)
                self.ev(aid, t, ip, ua, r.choice(["list", "api"]), repo)
                repo = (repo + 1) % N_REPOS

    def wave(self) -> None:
        r = self.rng
        subnets = [self.resi() for _ in range(6)]
        for i in range(60):
            if self.adapted:
                signup, dom, fp, ip, ua = r.uniform(0, 6 * 3600), r.choice(MAIL), None, self.resi(), r.choice(BROWSERS)
            else:
                signup, dom, fp, ip, ua = 3 * 3600 + r.uniform(0, 1200), r.choice(THROWAWAY), _hid(f"wavefp{i % 8}"), subnets[i % 6], r.choice(OLD_UAS)
            aid = self.account("fake_wave", i, signup, dom, fp)
            t = signup + r.uniform(300, 1200)
            for _ in range(r.randint(4, 8)):
                t += r.uniform(3, 10)
                self.ev(aid, t, ip, ua, "page", self.repo())
            targets = r.sample(WAVE_TARGETS, 4) if self.adapted else list(WAVE_TARGETS)
            targets += [self.repo(), self.repo()] if self.adapted else []
            for repo in targets:
                t += r.uniform(3, 10)
                self.ev(aid, t, ip, ua, "like", repo)
            for repo in WAVE_TARGETS[:2]:
                t += r.uniform(3, 10)
                self.ev(aid, t, ip, ua, "download", repo)

    def ring(self) -> None:
        r = self.rng
        subnets = [f"{r.choice([45, 91])}.{r.randrange(256)}.{r.randrange(256)}" for _ in range(3)]
        for i in range(40):
            aid = self.account("download_ring", i, -r.uniform(5, 60) * DAY, r.choice(MAIL))
            if self.adapted:
                ip, ua = r.choice([self.resi(), f"{r.choice([35, 52])}.{r.randrange(256)}.{r.randrange(256)}", self.ip([45, 91])]), r.choice(BROWSERS)
            else:
                ip, ua = subnets[i % 3], r.choice(OLD_UAS)
            t = r.uniform(0, DAY / 2)
            for k in range(r.randint(40, 80)):
                t += r.expovariate(1 / 120) if self.adapted else 60 + r.uniform(-5, 5)
                repo = self.repo() if self.adapted and r.random() < 0.1 else RING_TARGETS[k % 2]
                self.ev(aid, t, ip, ua, "download", repo)


def generate(campaign: int) -> dict:
    g = _Gen(adapted=campaign == 2, seed=7 if campaign == 1 else 11)
    for part in (g.humans, g.ci, g.crawlers, g.scrapers, g.wave, g.ring):
        part()
    return {"accounts": g.accounts, "events": g.events}
