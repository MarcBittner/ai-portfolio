"""The property system the agent reads and writes: invented reservations, fees and house rules."""

HOTEL = "Harbor Lane Hotel"
STANDARD_CHECKOUT = "11:00"
LATE_CHECKOUT = {"13:00": 3000, "15:00": 6000}
BREAKFAST_CENTS = 1800
AUTO_LIMIT_CENTS = 4000
FREE_CANCEL_HOURS = 48
INFO = {
    "parking": "Parking is in the garage on Dock Street, $22 a night. No booking is needed.",
    "wifi": "Wifi network HarborLane is free. The password is on your key card sleeve.",
    "pets": "Dogs under 25 kg are welcome in ground floor rooms. Tell us before you arrive.",
}

# code, guest, room, nights, adults, arrives_in_hours, rate_cents, next_arrival_time
RESERVATIONS = [
    ("HL-2041", "Priya Shah", "204", 2, 2, 72, 18900, None),
    ("HL-2042", "Diego Ruiz", "311", 3, 1, 20, 21500, None),
    ("HL-2043", "Mei Tanaka", "108", 1, 2, 96, 17400, "13:30"),
    ("HL-2044", "Jonas Weber", "402", 2, 1, 144, 24900, None),
]


def money(cents: int) -> str:
    return f"${cents / 100:.2f}".removesuffix(".00")


def seed(conn) -> None:
    for code, guest, room, nights, adults, hours, rate, nxt in RESERVATIONS:
        conn.execute(
            "INSERT INTO reservations (code, guest, room, nights, adults, arrives_in_hours, rate_cents, "
            "next_arrival_time) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            (code, guest, room, nights, adults, hours, rate, nxt))


class Timeout(Exception):
    pass


class PropertySystem:
    """Every write carries an idempotency key, so a retry after a lost reply cannot charge twice."""

    def __init__(self, conn, drop_replies: int = 0):
        self.conn = conn
        self.drop_replies = drop_replies

    def reservation(self, code: str) -> dict:
        row = self.conn.execute("SELECT * FROM reservations WHERE code = %s", (code,)).fetchone()
        if not row:
            raise KeyError(code)
        return row

    def apply(self, code: str, action: dict, key: str) -> bool:
        cur = self.conn.execute(
            "INSERT INTO charges (reservation, label, cents, idempotency_key) VALUES (%s, %s, %s, %s) "
            "ON CONFLICT (idempotency_key) DO NOTHING",
            (code, action["label"], action["cents"], key))
        applied = cur.rowcount == 1
        if applied:
            if action["kind"] == "late_checkout":
                self.conn.execute("UPDATE reservations SET checkout_time = %s WHERE code = %s", (action["time"], code))
            elif action["kind"] == "breakfast":
                self.conn.execute("UPDATE reservations SET breakfast = true WHERE code = %s", (code,))
            elif action["kind"] == "cancel":
                self.conn.execute("UPDATE reservations SET status = 'cancelled' WHERE code = %s", (code,))
        if self.drop_replies:
            self.drop_replies -= 1
            raise Timeout("property system did not answer")
        return applied
