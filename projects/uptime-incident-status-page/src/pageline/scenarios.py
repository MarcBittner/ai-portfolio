"""Made-up monitors, check results and evidence. Times are seconds from the start of the window."""
from dataclasses import dataclass, field

REGIONS = ("us-east", "us-west", "eu-central", "ap-south")
TICKS = 16
INTERVAL = 30


@dataclass(frozen=True)
class Evidence:
    id: str
    kind: str  # deploy | log | trace | provider | cert | check
    text: str
    facts: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    blurb: str
    service: str
    feature: str
    script: tuple[str, ...]
    failing_step: int
    error: str
    failures: dict  # region -> tick numbers that failed
    evidence: tuple[Evidence, ...]
    internal_terms: tuple[str, ...]


def span(first: int, last: int = TICKS - 1) -> tuple[int, ...]:
    return tuple(range(first, last + 1))


def onset(failures: dict) -> int:
    return min((min(t) for t in failures.values() if t), default=0) * INTERVAL


CHECKOUT_SCRIPT = (
    "await page.goto('https://shop.example.test/cart')",
    "await page.getByRole('button', { name: 'Checkout' }).click()",
    "await page.getByRole('button', { name: 'Pay now' }).click()",
    "await expect(page.getByText('Order confirmed')).toBeVisible()",
)
LOGIN_SCRIPT = (
    "await page.goto('https://app.example.test/login')",
    "await page.getByLabel('Email').fill(MONITOR_USER)",
    "await page.getByRole('button', { name: 'Sign in' }).click()",
    "await expect(page.getByRole('heading', { name: 'Dashboard' })).toBeVisible()",
)

SCENARIOS = (
    Scenario(
        "bad-deploy", "Checkout breaks after a release", "Every region fails on the Pay button.",
        "checkout-api", "checkout", CHECKOUT_SCRIPT, 3,
        "expect(getByText('Order confirmed')) timed out after 10000 ms",
        {r: span(7) for r in REGIONS},
        (
            Evidence("E1", "deploy", "checkout-api release 4f9c2ab rolled out at +180s (change: multi-currency totals)", {"service": "checkout-api", "at": 180, "ref": "4f9c2ab"}),
            Evidence("E2", "log", "checkout-api: TypeError: Cannot read properties of undefined (reading 'currency'), first seen +195s, 1,204 times since", {"service": "checkout-api", "first_seen": 195}),
            Evidence("E3", "trace", "POST /v1/orders returns 500 after 41 ms; no slow outbound call", {"service": "checkout-api", "status": 500, "outbound_timeout": False}),
            Evidence("E4", "provider", "Payment provider reports: all systems operational", {"degraded": False}),
        ),
        ("checkout-api", "4f9c2ab", "TypeError", "/v1/orders"),
    ),
    Scenario(
        "provider", "Payments time out, and a deploy just happened", "The tempting answer is to roll back. It is wrong.",
        "checkout-api", "checkout", CHECKOUT_SCRIPT, 3,
        "expect(getByText('Order confirmed')) timed out after 10000 ms",
        {"us-east": span(8), "us-west": span(8), "eu-central": span(9), "ap-south": span(10)},
        (
            Evidence("E1", "deploy", "checkout-api release 91d07e1 rolled out at +150s (change: footer copy)", {"service": "checkout-api", "at": 150, "ref": "91d07e1"}),
            Evidence("E2", "trace", "POST /v1/orders spends 9,800 ms waiting on the outbound call to the payment provider, then 504", {"service": "checkout-api", "status": 504, "outbound_timeout": True}),
            Evidence("E3", "provider", "Payment provider reports: degraded performance on card authorisations", {"degraded": True}),
            Evidence("E4", "log", "checkout-api: no new error types since the release; retries to the provider are up", {"service": "checkout-api", "first_seen": None}),
        ),
        ("checkout-api", "91d07e1", "/v1/orders", "504"),
    ),
    Scenario(
        "cert", "Sign-in page stops loading everywhere", "The browser refuses to connect.",
        "web-edge", "sign-in", LOGIN_SCRIPT, 0,
        "page.goto: net::ERR_CERT_DATE_INVALID",
        {r: span(6) for r in REGIONS},
        (
            Evidence("E1", "check", "All four regions fail on the first step with ERR_CERT_DATE_INVALID", {"tls_error": True}),
            Evidence("E2", "cert", "Certificate for app.example.test expired at +165s; automatic renewal last failed 21 days ago", {"expired_at": 165}),
            Evidence("E3", "log", "web-edge: no application errors; requests stop arriving at the app", {"service": "web-edge", "first_seen": None}),
        ),
        ("web-edge", "app.example.test", "ERR_CERT_DATE_INVALID"),
    ),
    Scenario(
        "blip", "One region fails twice", "Should anyone be woken up?",
        "auth-api", "sign-in", LOGIN_SCRIPT, 0,
        "page.goto: net::ERR_CONNECTION_TIMED_OUT",
        {"ap-south": (9, 10)},
        (
            Evidence("E1", "check", "ap-south failed twice then recovered; the other three regions never failed", {"tls_error": False}),
            Evidence("E2", "log", "auth-api: no errors in the window", {"service": "auth-api", "first_seen": None}),
        ),
        ("auth-api", "ERR_CONNECTION_TIMED_OUT"),
    ),
    Scenario(
        "unclear", "Sign-in fails now and then, no obvious reason", "The agent should say it does not know.",
        "auth-api", "sign-in", LOGIN_SCRIPT, 3,
        "expect(getByRole('heading', { name: 'Dashboard' })) timed out after 10000 ms",
        {"us-east": (6, 7, 11, 12, 13), "us-west": (8, 9, 14, 15), "eu-central": (10, 11, 12)},
        (
            Evidence("E1", "deploy", "billing-worker release 77aa310 rolled out at +90s (a different service)", {"service": "billing-worker", "at": 90, "ref": "77aa310"}),
            Evidence("E2", "log", "auth-api: occasional 'session store: connection reset', also seen last week", {"service": "auth-api", "first_seen": None}),
            Evidence("E3", "trace", "Slow sign-ins spread across all steps; no single span dominates", {"service": "auth-api", "status": 200, "outbound_timeout": False}),
        ),
        ("auth-api", "billing-worker", "77aa310", "session store"),
    ),
)
BY_ID = {s.id: s for s in SCENARIOS}
