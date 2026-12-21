from __future__ import annotations

from dataclasses import dataclass, field

PROMOTE_MIN_ENGAGEMENTS = 3
PROMOTE_MIN_SUCCESS = 0.7


@dataclass
class Engagement:
    pattern: str
    sector: str
    outcome: str
    weeks_to_first_value: int
    note: str = ""


SEED = [
    Engagement("shared-claude-md", "retail bank", "success", 1, "Rules file reviewed like code; first-pass review comments fell"),
    Engagement("shared-claude-md", "insurer", "success", 2),
    Engagement("shared-claude-md", "logistics", "success", 1),
    Engagement("shared-claude-md", "health records", "partial", 3, "Rules drifted until an owner was named"),
    Engagement("test-first-fix-loop", "retail bank", "success", 2),
    Engagement("test-first-fix-loop", "insurer", "success", 3),
    Engagement("pr-review-agent", "logistics", "success", 2),
    Engagement("pr-review-agent", "health records", "failed", 6, "Reviewer agent had no repo context, comments were noise"),
    Engagement("legacy-modernisation-agent", "insurer", "partial", 8, "Needed a characterisation-test suite first"),
]


@dataclass
class Library:
    items: list[Engagement] = field(default_factory=lambda: list(SEED))

    def add(self, e: Engagement) -> None:
        if e.outcome not in {"success", "partial", "failed"}:
            raise ValueError("outcome must be success, partial or failed")
        if not e.pattern.strip() or not e.sector.strip():
            raise ValueError("pattern and sector are required")
        if not 0 <= e.weeks_to_first_value <= 52:
            raise ValueError("weeks_to_first_value must be 0..52")
        self.items.append(e)

    def summary(self) -> list[dict]:
        names = sorted({e.pattern for e in self.items})
        rows = []
        for n in names:
            es = [e for e in self.items if e.pattern == n]
            ok = sum(1 for e in es if e.outcome == "success")
            rate = ok / len(es)
            promoted = len(es) >= PROMOTE_MIN_ENGAGEMENTS and rate >= PROMOTE_MIN_SUCCESS
            if promoted:
                status = "methodology"
            elif len(es) < PROMOTE_MIN_ENGAGEMENTS:
                status = "needs more engagements"
            else:
                status = "fix before reuse"
            rows.append({
                "pattern": n,
                "engagements": len(es),
                "success_rate": round(rate, 2),
                "median_weeks": sorted(e.weeks_to_first_value for e in es)[len(es) // 2],
                "sectors": sorted({e.sector for e in es}),
                "lessons": [e.note for e in es if e.note],
                "status": status,
            })
        return rows

    def methodology(self) -> str:
        lines = ["# Deployment methodology (generated from engagement results)", ""]
        for r in self.summary():
            if r["status"] != "methodology":
                continue
            lines += [
                f"## {r['pattern']}",
                f"Worked in {r['engagements']} engagements across {', '.join(r['sectors'])}; success rate {int(r['success_rate'] * 100)}%; first value in about {r['median_weeks']} week(s).",
            ]
            lines += [f"- Lesson: {x}" for x in r["lessons"]]
            lines.append("")
        if len(lines) == 2:
            lines.append("No pattern has enough results yet.")
        return "\n".join(lines)
