"""The SQL between the four files and the twelve numbers, kept as its parts.

Each output column is one expression over one FROM and WHERE, so each can be compiled alone.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Step:
    words: str
    columns: dict
    source: str
    group: str = ""

    def select(self, columns):
        return f"SELECT {columns} FROM {self.source}" + (f" GROUP BY {self.group}" if self.group else "")

    @property
    def sql(self):
        return self.select(", ".join(f"{expr} AS {name}" for name, expr in self.columns.items()))


@dataclass(frozen=True)
class Number:
    team: str
    title: str
    unit: str
    expr: str
    source: str

    @property
    def sql(self):
        return f"SELECT {self.expr} FROM {self.source}"


STEPS = {
    "paid": Step(
        words="who paid enough",
        columns={"loan_id": "l.loan_id", "short": "coalesce(sum(p.amount), 0) < l.amount_due"},
        source="loans l LEFT JOIN payments p ON p.loan_id = l.loan_id",
        group="l.loan_id",
    )
}

_ACTIVE = "paid q JOIN loans l ON l.loan_id = q.loan_id WHERE l.status = 'active'"

NUMBERS = {
    "owed": Number("Credit", "Money still owed on all loans", "money",
                   "coalesce(sum(principal_owed), 0)", "loans"),
    "late30": Number("Credit", "Loans more than 30 days late", "count",
                     "count(*)", _ACTIVE + " AND q.short AND l.days_unpaid > 30"),
    "late_share": Number("Credit", "Share of loans late", "share",
                         "(1000 * coalesce(sum(q.short AND l.days_unpaid > 0), 0) + count(*) / 2)"
                         " / max(count(*), 1)", _ACTIVE),
    "waiting": Number("Credit", "Applications waiting for a decision", "count",
                      "count(*)", "applications WHERE status = 'waiting'"),
    "received": Number("Finance", "Payments received", "money", "coalesce(sum(amount), 0)", "payments"),
    "interest": Number("Finance", "Interest earned", "money", "coalesce(sum(interest), 0)", "payments"),
    "fees": Number("Finance", "Late fees collected", "money", "coalesce(sum(late_fee), 0)", "payments"),
    "bank": Number("Finance", "Deposits at the bank", "money", "coalesce(sum(amount), 0)", "deposits"),
    "posted": Number("Operations", "Number of payments posted", "count", "count(*)", "payments"),
    "calls": Number("Operations", "Borrowers to call today", "count", "count(*)", _ACTIVE + " AND q.short"),
    "paid_out": Number("Operations", "Loans paid out", "count", "count(*)", "loans WHERE paid_out_today > 0"),
    "paper": Number("Operations", "Applications with a paper missing", "count",
                    "count(*)", "applications WHERE paper_missing <> ''"),
}
