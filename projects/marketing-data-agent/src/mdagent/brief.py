"""Campaign brief: an audience drafted from warehouse numbers, then proposed, approved by a
human, simulated (never sent) and audited. Code computes the audience and the forecast."""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field

from . import llm, sqlguard, verify
from .audit import AuditLog
from .warehouse import CHANNELS, PLANS, REGIONS, SEGMENTS, Warehouse

_COLS = {"segment": SEGMENTS, "region": REGIONS, "plan": PLANS}
SEND_CAP = 5000


@dataclass
class Brief:
    id: int
    audience: dict
    audience_size: int
    channel: str
    channel_rates: dict
    expected_conversions: int
    expected_revenue: float
    message: str
    message_source: str
    audience_sql: str
    status: str = "proposed"
    simulation: dict = field(default_factory=dict)
    notes: list = field(default_factory=list)


class BriefDesk:
    def __init__(self, wh: Warehouse, audit: AuditLog):
        self.wh, self.audit = wh, audit
        self.briefs: dict[int, Brief] = {}
        self._ids = itertools.count(1)

    def _where(self, audience: dict) -> str:
        parts = ["c.email_opt_in = 1"]
        for k, v in audience.items():
            if k not in _COLS or v not in _COLS[k]:
                raise ValueError(f"unsupported audience filter {k}={v}")
            parts.append(f"c.{k} = '{v}'")
        return " AND ".join(parts)

    def propose(self, audience: dict, visitor: str = "", use_model: bool = False) -> Brief:
        where = self._where(audience)
        con = self.wh.con
        sql = f"SELECT COUNT(*) AS n FROM customers c WHERE {where}"
        size = sqlguard.run(con, sql).rows[0][0]
        rates = {}
        for ch in CHANNELS:
            q = (f"SELECT COUNT(*), SUM(s.clicked), SUM(s.converted), SUM(s.revenue) FROM sends s "
                 f"JOIN campaigns k ON k.campaign_id = s.campaign_id "
                 f"JOIN customers c ON c.customer_id = s.customer_id "
                 f"WHERE k.channel = '{ch}' AND {where}")
            n, clicks, conv, rev = sqlguard.run(con, q).rows[0]
            if n:
                rates[ch] = {"sends": n, "click_pct": round(100.0 * clicks / n, 2),
                             "conversion_pct": round(100.0 * conv / n, 2),
                             "revenue_per_conversion": round(rev / conv, 2) if conv else 0.0}
        notes = []
        if not rates or size == 0:
            raise ValueError("no reachable audience for that selection")
        best = max(rates, key=lambda c: rates[c]["conversion_pct"])
        r = rates[best]
        conv = round(size * r["conversion_pct"] / 100.0)
        rev = round(conv * r["revenue_per_conversion"], 2)
        desc = ", ".join(f"{k} {v}" for k, v in audience.items()) or "all opted-in customers"
        an = "an" if best == "email" else "a"
        own = (f"Send {an} {best} to {verify.fmt(size)} opted-in customers ({desc}). Based on past "
               f"sends this audience converts at {verify.fmt(r['conversion_pct'])} percent.")
        text, src = own, "code-written template"
        if use_model and llm.configured():
            try:
                rep = llm.chat(
                    "Write a two-sentence internal campaign brief. Use only the numbers given.",
                    f"audience: {desc}; size {size}; channel {best}; conversion "
                    f"{r['conversion_pct']} percent", visitor, 120)
                nums = [size, r["conversion_pct"]]
                chk = verify.check_narration(rep.text, [], nums, own)
                text, src = chk.text, (f"model via gateway ({rep.tier})" if chk.ok
                                       else "code-written (model brief rejected)")
                if not chk.ok:
                    notes.append("model brief stated numbers not in the data: " +
                                 ", ".join(chk.bad_numbers))
            except llm.GatewayUnavailable as e:
                notes.append(f"gateway unavailable ({e}); template used")
        b = Brief(next(self._ids), audience, size, best, rates, conv, rev, text, src, sql, notes=notes)
        self.briefs[b.id] = b
        self.audit.add("brief_proposed", b.id, f"{desc} via {best}")
        return b

    def decide(self, brief_id: int, approve: bool, reviewer: str = "reviewer") -> Brief:
        b = self.briefs[brief_id]
        if b.status != "proposed":
            raise ValueError(f"brief is already {b.status}")
        if not approve:
            b.status = "rejected"
            self.audit.add("brief_rejected", b.id, reviewer)
            return b
        b.status = "approved"
        self.audit.add("brief_approved", b.id, reviewer)
        n = min(b.audience_size, SEND_CAP)
        b.simulation = {"dry_run": True, "would_send": n, "channel": b.channel,
                        "messages_actually_sent": 0,
                        "expected_conversions": b.expected_conversions,
                        "expected_revenue": b.expected_revenue}
        b.status = "simulated"
        self.audit.add("brief_simulated", b.id, f"dry run, {n} messages, none sent")
        return b
