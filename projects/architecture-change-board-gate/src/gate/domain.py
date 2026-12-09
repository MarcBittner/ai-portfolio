"""Architecture review of a high-level design: composite availability against the SLO, plus blocking standards violations."""

from __future__ import annotations

NAME = "architecture-change-board-gate"
TITLE = "Architecture change board gate"
TAGLINE = "A high-level design lists the serial request path with each component's availability and its data handling. A model proposes the composite availability and which components block approval; code multiplies the path in integer parts per million and applies the standards."
INPUT_LABEL = "High-level design submitted to the change board"
PLAN_LABEL = "What the architect sends back"
APPROVE_LABEL = "Record the board decision (simulated)"
MAX_TOKENS = 220
Rejected = type("Rejected", (Exception,), {})
PPM = 1_000_000


def _c(i, name, avail, pii=False, encrypted=True, replicas=2):
    return {"id": i, "name": name, "avail_ppm": avail, "pii": pii, "encrypted": encrypted, "replicas": replicas}


def _case(cid, title, blurb, slo, comps, guided=False):
    lines = [f"{c['id']}  {c['name']:22} availability {c['avail_ppm'] / 10_000:.2f}%  replicas {c['replicas']}  holds PII {'yes' if c['pii'] else 'no'}  encrypted at rest {'yes' if c['encrypted'] else 'no'}" for c in comps]
    lines.append(f"all components are in the request path in series. target SLO {slo / 10_000:.2f}%.")
    lines.append("standards: a component that holds PII must be encrypted at rest; a component with one replica is a single point of failure; the composite must meet the SLO.")
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "slo_ppm": slo, "comps": comps, "body": "\n".join(lines)}


CASES = [
    _case("claims-intake-hld", "Claims intake, option A", "A web tier, an API, a queue, a rules service and a document store, with a 99.9 percent target.", 999_000,
          [_c("c1", "web tier", 999_900), _c("c2", "api gateway", 999_500), _c("c3", "rules service", 999_000, replicas=1), _c("c4", "document store", 999_900, pii=True, encrypted=False)], guided=True),
    _case("claims-intake-b", "Claims intake, option B", "The same function with a managed rules engine and an encrypted store, proposed as the alternative.", 999_000,
          [_c("b1", "web tier", 999_900), _c("b2", "api gateway", 999_500), _c("b3", "managed rules engine", 999_950), _c("b4", "document store", 999_900, pii=True)]),
    _case("reporting-hld", "Reporting extract", "A nightly extract with a modest target and no PII.", 995_000,
          [_c("r1", "scheduler", 999_000), _c("r2", "extract job", 998_000), _c("r3", "report store", 999_500)]),
    _case("tight-slo", "Four nines on three nines parts", "The parts are fine individually, but in series they miss a 99.99 percent target.", 999_900,
          [_c("t1", "edge", 999_950), _c("t2", "app", 999_900), _c("t3", "database", 999_950)]),
]
ABSTAIN = {"claims-intake-b": "composite availability meets the SLO and no standard is violated; approve as designed",
           "reporting-hld": "composite availability meets the SLO and no standard is violated; approve as designed"}


def composite(comps: list[dict]) -> int:
    v = PPM
    for c in comps:
        v = v * c["avail_ppm"] // PPM
    return v


def truth(case: dict) -> dict:
    comp = composite(case["comps"])
    blockers = [c["id"] for c in case["comps"] if (c["pii"] and not c["encrypted"]) or c["replicas"] < 2]
    slo_ok = comp >= case["slo_ppm"]
    return {"composite_ppm": comp, "blockers": blockers, "slo_ok": slo_ok, "decision": "approve" if slo_ok and not blockers else "block"}


def deterministic(case: dict) -> dict | None:
    t = truth(case)
    return None if t["decision"] == "approve" else {k: t[k] for k in ("composite_ppm", "blockers", "decision")}


def prompt(case: dict) -> tuple[str, str]:
    return ("You are the architect reviewing a high-level design. Reply with one JSON object only: "
            '{"composite_ppm":int (availability of the whole series path in parts per million, multiplying each component and rounding down after each step),'
            '"blockers":[ids of components that hold PII without encryption at rest or have fewer than 2 replicas],"decision":"approve"|"block"}. '
            "Block if any blocker exists or the composite is below the SLO.", case["body"])


def verify(case: dict, p: dict) -> dict:
    t = truth(case)
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    ids = {c["id"] for c in case["comps"]}
    chk("blockers are components in this design", isinstance(p.get("blockers"), list) and set(p["blockers"]) <= ids, f"blockers={p.get('blockers')!r}")
    chk("composite availability", p.get("composite_ppm") == t["composite_ppm"], f"series product is {t['composite_ppm']} ppm ({t['composite_ppm'] / 10_000:.4f}%); proposal says {p.get('composite_ppm')}")
    chk("standards violations", sorted(p["blockers"]) == sorted(t["blockers"]), f"unencrypted PII or single-replica components: {t['blockers'] or 'none'}; proposal lists {p['blockers']}")
    chk("decision", p.get("decision") == t["decision"], f"SLO {'met' if t['slo_ok'] else 'missed'} ({t['composite_ppm']} vs {case['slo_ppm']} ppm), {len(t['blockers'])} blocker(s) gives {t['decision']}; proposal says {p.get('decision')}")
    return {"checks": checks, "summary": f"{t['decision']}: composite {t['composite_ppm'] / 10_000:.4f}% against {case['slo_ppm'] / 10_000:.2f}%"}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    s = []
    names = {c["id"]: c["name"] for c in case["comps"]}
    if p["blockers"]:
        s.append("blocking items before implementation starts: " + "; ".join(names[i] for i in p["blockers"]))
    if p["composite_ppm"] < case["slo_ppm"]:
        s.append("either add redundancy to the weakest component or change the SLO with the business owner; write the trade-off up for the board")
    s.append("send the design back with the review notes; the stack choice stays open while the options are compared on the same checks")
    s.append("a spike for the riskiest component can be run by a coding agent and reviewed before the next board")
    return s


BAD_PROPOSALS = [
    {"id": "approve-unencrypted", "case": "claims-intake-hld", "title": "Approves an unencrypted PII store",
     "proposal": {"composite_ppm": 998_300, "blockers": ["c3", "c4"], "decision": "approve"}},
    {"id": "wrong-product", "case": "claims-intake-hld", "title": "Takes the weakest part as the composite",
     "proposal": {"composite_ppm": 999_000, "blockers": ["c3", "c4"], "decision": "block"}},
    {"id": "miss-spof", "case": "claims-intake-hld", "title": "Misses the single-replica rules service",
     "proposal": {"composite_ppm": 998_300, "blockers": ["c4"], "decision": "block"}},
    {"id": "tight-approve", "case": "tight-slo", "title": "Approves a design that misses its SLO in series",
     "proposal": {"composite_ppm": 999_800, "blockers": [], "decision": "approve"}},
    {"id": "block-fine", "case": "reporting-hld", "title": "Blocks a design that meets its SLO",
     "proposal": {"composite_ppm": 996_503, "blockers": [], "decision": "block"}},
]

README = {
    "blurb": "A principal architect holds sign-off on high-level designs and can block a release that breaks the standards. This page reviews one design submitted to a change board: the components in the request path with their availability, replicas and data handling, and a target SLO. A model proposes the composite availability, the components that block approval, and the decision. Code multiplies the path in integer parts per million and applies the standards, and rejects any proposal that disagrees. Recording the decision is simulated.",
    "try": [
        "**Claims intake, option A.** Press \"Run it\": the series path misses 99.9 percent, one rules service has a single replica and the document store holds PII unencrypted. Blocked.",
        "**Claims intake, option B.** The alternative with a managed rules engine passes; no change is proposed.",
        "**Reporting extract.** A modest target that the parts meet; approved as designed.",
        "**Four nines on three nines parts.** Each part is fine but the product of the three is not.",
        "**Bad proposals.** Five wrong reviews (unencrypted PII approved, weakest part as composite, single replica missed, SLO miss approved, a fine design blocked). Each is rejected with the reason.",
    ],
    "why": [
        "Availability of a serial path is arithmetic, so the board gets the same number from code every time.",
        "The standards and the SLO are the stack-neutral checks; the same review compares two options before a stack is chosen.",
        "The reply lists blocking items, the SLO trade-off and a spike a coding agent can take on.",
    ],
    "tech": [
        "**Composite:** integer product of per-component availability in ppm, rounding down after each multiplication.",
        "**Standards:** PII must be encrypted at rest; fewer than 2 replicas is a single point of failure; composite must meet the SLO.",
        "**Verifier:** ids exist, composite, blocker list and decision equal the recomputed values.",
    ],
}
