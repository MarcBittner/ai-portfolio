"""WCS routing: one PLC scan telegram in, at most one divert command out."""

REJECT = "R1"
NO_READ = "??????"


class BadTelegram(ValueError):
    pass


def parse_scan(telegram: str):
    parts = telegram.strip().split("|")
    if len(parts) != 4 or parts[0] != "SCAN" or not parts[2].isdigit() or not parts[3]:
        raise BadTelegram("expected SCAN|<scanner>|<sequence>|<barcode>")
    return parts[1], int(parts[2]), parts[3]


class Router:
    """Lanes that serve a carrier are tried in order; `has_room` says whether one can take a carton now."""

    def __init__(self, carrier_of, lanes_for, has_room):
        self.carrier_of = carrier_of
        self.lanes_for = lanes_for
        self.has_room = has_room
        self.seen: set = set()

    def route(self, telegram: str):
        scanner, seq, barcode = parse_scan(telegram)
        # PLCs resend a telegram when the acknowledgement is slow; a resend must not divert twice.
        if (scanner, seq) in self.seen:
            return {"command": None, "reason": "duplicate telegram ignored"}
        self.seen.add((scanner, seq))
        if barcode == NO_READ:
            return self._divert(REJECT, barcode, "no read, send to reject lane")
        carrier = self.carrier_of(barcode)
        if carrier is None:
            return self._divert(REJECT, barcode, "barcode not in any released order")
        for lane in self.lanes_for(carrier):
            if self.has_room(lane):
                return self._divert(lane, barcode, f"{carrier} lane")
        return {"command": None, "reason": f"no {carrier} lane can take it, recirculate"}

    @staticmethod
    def _divert(lane, barcode, reason):
        return {"command": f"DIVERT|{lane}|{barcode}", "lane": lane, "reason": reason}
