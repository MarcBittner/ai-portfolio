"""An invented week: 14 people in two cities, eight events and 16 incidents."""
from datetime import date

from .model import Event, Incident, Person, Scenario

LA, LN = "Los Angeles", "London"
MON_FRI, TUE_SAT, WED_SUN, SUN_THU = [0, 1, 2, 3, 4], [1, 2, 3, 4, 5], [2, 3, 4, 5, 6], [0, 1, 2, 3, 6]


def _p(id, team, city, days, start, end, rate):
    return Person(id=id, team=team, city=city, days=days, start=start, end=end, rate=rate)


def _e(day, name, site, city, doors, start, end, people):
    return Event(day=day, name=name, site=site, city=city, doors=doors, start=start, end=end, people=people)


def _i(title, day, time, city, needs, minutes):
    return Incident(title=title, day=day, time=time, city=city, needs=needs.split(), minutes=minutes)


def sample() -> Scenario:
    return Scenario(
        week=date(2027, 2, 8),
        people=[
            _p("LA-desk-1", "desk", LA, MON_FRI, "08:00", "17:00", 46),
            _p("LA-desk-2", "desk", LA, MON_FRI, "08:00", "17:00", 46),
            _p("LA-desk-3", "desk", LA, TUE_SAT, "09:00", "18:00", 44),
            _p("LA-desk-4", "desk", LA, WED_SUN, "08:00", "17:00", 44),
            _p("LN-desk-1", "desk", LN, MON_FRI, "08:00", "17:00", 42),
            _p("LN-desk-2", "desk", LN, SUN_THU, "08:00", "17:00", 42),
            _p("LN-desk-3", "desk", LN, TUE_SAT, "08:00", "17:00", 42),
            _p("LA-network-1", "network", LA, MON_FRI, "08:00", "17:00", 78),
            _p("LA-network-2", "network", LA, TUE_SAT, "10:00", "19:00", 78),
            _p("LN-network-1", "network", LN, MON_FRI, "08:00", "17:00", 70),
            _p("LN-network-2", "network", LN, TUE_SAT, "10:00", "19:00", 70),
            _p("LA-lead-1", "lead", LA, MON_FRI, "08:00", "17:00", 105),
            _p("LA-lead-2", "lead", LA, TUE_SAT, "09:00", "18:00", 105),
            _p("LN-lead-1", "lead", LN, MON_FRI, "08:00", "17:00", 98),
        ],
        events=[
            _e(1, "Ice hockey", "Harbor Arena", LA, "18:00", "19:30", "22:15", 17100),
            _e(2, "Arena concert", "Riverside Dome", LN, "18:30", "20:00", "22:45", 14500),
            _e(3, "Basketball", "Harbor Arena", LA, "18:00", "19:30", "22:00", 18200),
            _e(4, "Pop concert", "Harbor Arena", LA, "18:30", "20:00", "23:00", 16400),
            _e(5, "Comedy tour", "Riverside Dome", LN, "18:00", "19:30", "22:00", 11800),
            _e(5, "Basketball", "Harbor Arena", LA, "18:00", "19:30", "22:00", 17900),
            _e(5, "Soccer opener", "Coastline Park", LA, "18:00", "19:30", "21:30", 24500),
            _e(6, "Family ice show", "Harbor Arena", LA, "14:00", "15:00", "17:00", 9200),
        ],
        incidents=[
            _i("Ticket scanners offline at the north doors", 1, "18:20", LA, "desk network", 35),
            _i("Card readers slow at the food stands", 1, "20:10", LA, "desk network", 50),
            _i("Finance staff cannot sign in", 0, "09:15", LA, "desk", 40),
            _i("Shared mailbox stops receiving", 0, "16:40", LA, "desk", 45),
            _i("Production Wi-Fi drops for the touring crew", 2, "17:10", LN, "desk network", 60),
            _i("Security asks to cut off an infected media laptop", 3, "19:05", LA, "desk lead", 30),
            _i("Scoreboard feed frozen", 3, "18:45", LA, "desk network", 40),
            _i("Payroll export fails overnight", 3, "03:30", LA, "desk", 55),
            _i("Door scanners fall back to one gateway", 4, "19:10", LA, "desk network", 45),
            _i("Suspicious sign-in on a box office account", 4, "21:30", LA, "desk lead", 40),
            _i("Phones dead at the stage door", 5, "18:40", LN, "desk network", 45),
            _i("Parking gates stuck closed", 5, "17:45", LA, "desk network", 30),
            _i("Broadcast compound loses its uplink", 5, "19:20", LA, "desk network lead", 50),
            _i("Point of sale update stuck", 6, "15:40", LA, "desk network", 35),
            _i("Laptop will not start before a board call", 2, "08:20", LN, "desk", 30),
            _i("File share full", 6, "22:15", LA, "desk", 60),
        ],
    )
