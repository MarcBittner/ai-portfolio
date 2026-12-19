"""Stand-in for a claims clearinghouse: validates the payer id against its directory, dedupes on the claim control number,
and can lose a response after accepting a claim, which is what makes a naive retry create a duplicate."""
from __future__ import annotations

import threading
import time


class Rejected(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(f"{code} {message}")
        self.code = code
        self.message = message


class LostResponse(Exception):
    pass


class Clearinghouse:
    def __init__(self):
        self.lock = threading.Lock()
        self.accepted: dict[str, str] = {}
        self.calls = 0
        self.directory: set[str] = set()

    def reset(self, directory: set[str]) -> None:
        with self.lock:
            self.accepted.clear()
            self.calls = 0
            self.directory = set(directory)

    def stats(self) -> dict:
        with self.lock:
            return {"calls": self.calls, "distinct_claims": len(self.accepted)}

    def submit(self, ccn: str, payer_code: str, billed_cents: int, lose_first_response: bool = False) -> dict:
        time.sleep(0.04)
        with self.lock:
            self.calls += 1
            if payer_code not in self.directory:
                raise Rejected("AAA-79", f"unknown payer id '{payer_code}' (directory ids are 5 digits)")
            dup = ccn in self.accepted
            if not dup:
                self.accepted[ccn] = f"ACK-{len(self.accepted) + 1:05d}"
                if lose_first_response:
                    raise LostResponse("connection reset after the clearinghouse accepted the claim")
            return {"ack": self.accepted[ccn], "duplicate": dup, "billed_cents": billed_cents}
