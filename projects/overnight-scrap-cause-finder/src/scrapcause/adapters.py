"""Three read adapters. A real historian, ERP and document store would be joined here."""
import json
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .store import connect


class RecordUnavailable(Exception):
    pass


@dataclass(frozen=True)
class Procedure:
    doc: str
    rev: str
    speed: float
    lines: list[dict]


class Records:
    def __init__(self, db: Path, case_id: str, missing: str | None = None):
        self.db, self.case_id, self.missing = db, case_id, missing

    def _rows(self, source: str, where: str = "", args: tuple = ()) -> list[dict]:
        with closing(connect(self.db)) as con:
            found = con.execute(
                f"SELECT body FROM record WHERE case_id=? AND source=? {where} ORDER BY line_no",
                (self.case_id, source, *args)).fetchall()
        rows = [json.loads(body) for (body,) in found]
        for row in rows:
            row["at"] = datetime.fromisoformat(row["at"])
        return rows

    def machine_log(self) -> list[dict]:
        if self.missing == "log":
            raise RecordUnavailable("machine log")
        return self._rows("log")

    def orders(self) -> list[dict]:
        if self.missing == "order":
            raise RecordUnavailable("work order")
        return self._rows("orders")

    def notes(self, line: int) -> list[dict]:
        return self._rows("notes", "AND line=?", (line,))

    def procedure(self, line: int, product: str, at: datetime) -> Procedure:
        """The one revision in force for this line and tube at that hour, chosen by key and date."""
        if self.missing == "procedure":
            raise RecordUnavailable("written procedure")
        stamp = at.isoformat()
        with closing(connect(self.db)) as con:
            rows = con.execute(
                "SELECT doc,rev,line_no,kind,text,speed FROM procedure WHERE line=? AND product=? AND effective<=?"
                " AND (superseded IS NULL OR superseded>?) ORDER BY line_no", (line, product, stamp, stamp)).fetchall()
        if not rows:
            raise RecordUnavailable("written procedure")
        lines = [{"line_no": n, "kind": kind, "text": text} for _, _, n, kind, text, _ in rows]
        return Procedure(rows[0][0], rows[0][1], rows[0][5], lines)
