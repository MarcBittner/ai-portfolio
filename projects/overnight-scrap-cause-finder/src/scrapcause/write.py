"""The one write. Only the graph's step after the yes imports this."""
import math
from pathlib import Path

from .store import connect


def write_puller(db: Path, sid: str, value: float, *, released: float, band: tuple[float, float],
                 case: str = "C01", con=None) -> float:
    """Write the simulated machine's puller speed and read it back. The range is checked here, not by the machine."""
    if not (math.isfinite(value) and band[0] <= value <= band[1] and value == released):
        raise ValueError("value is not the released one")
    own = con is None
    con = con or connect(db)
    try:
        con.execute("UPDATE machine SET puller=?, writes=writes+1 WHERE sid=? AND case_id=?", (value, sid, case))
        row = con.execute("SELECT puller FROM machine WHERE sid=? AND case_id=?", (sid, case)).fetchone()
        if own:
            con.commit()
        return row[0] if row else None
    finally:
        if own:
            con.close()
