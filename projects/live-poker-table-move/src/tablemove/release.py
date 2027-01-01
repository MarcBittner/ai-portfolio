"""When may the new table software go out? An update empties one server at a time."""

DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")

# A made-up week. Players seated at each hour of an ordinary day ...
ORDINARY = (900, 820, 740, 660, 520, 430, 420, 450, 500, 560, 620, 700,
            780, 820, 850, 900, 950, 1050, 1150, 1300, 1400, 1350, 1200, 1050)
# ... and where a day differs: the big Sunday tournament and its long night.
OTHER = {
    (6, 18): 1500, (6, 19): 1620, (6, 20): 1640, (6, 21): 1700, (6, 22): 1700, (6, 23): 1650,
    (0, 0): 1500, (0, 1): 1300, (0, 2): 1150, (0, 3): 1100, (0, 4): 800,
}
# (day, from hour, to hour); day 0 is Monday.
TOURNAMENTS = ((6, 18, 24), (0, 0, 3), (2, 19, 23), (4, 19, 23), (5, 19, 23))


def players(day, hour):
    return OTHER.get((day, hour), ORDINARY[hour])


def tournament_running(day, hour):
    return any(d == day and start <= hour < end for d, start, end in TOURNAMENTS)


def first_quiet_hour(players_three_servers_carry, day=6, hour=20):
    """The first hour after `day`, `hour` with room on three servers and no tournament."""
    for step in range(1, 7 * 24 + 1):
        d, h = (day + (hour + step) // 24) % 7, (hour + step) % 24
        if players(d, h) <= players_three_servers_carry and not tournament_running(d, h):
            return DAYS[d], h
    return None


def said(hour):
    return f"{hour % 12 or 12} {'AM' if hour < 12 else 'PM'}"
