"""Fictional teams, partner apps and the scope catalogue."""

SCOPES = {
    "games:read": "See the game schedule and scores",
    "games:write": "Postpone or change games",
    "roster:read": "See player first names and jersey numbers",
    "guardians.contact:read": "See parent and guardian email and phone",
    "payments:read": "See registration fee payments",
    "coaches:read": "See coach names and roles",
}

APPS = {
    "game-day-texts": {
        "name": "Game Day Texts",
        "pitch": "Texts each family a reminder the day before their child's game.",
        "requested": ["games:read", "games:write", "roster:read",
                      "guardians.contact:read", "payments:read"],
    },
    "league-scoreboard": {
        "name": "League Scoreboard",
        "pitch": "Shows every team's schedule and final scores on the league website.",
        "requested": ["games:read", "roster:read"],
    },
    "coach-clipboard": {
        "name": "Coach Clipboard",
        "pitch": "Shows today's lineup with player names and lets the coach postpone a game for weather.",
        "requested": ["games:read", "games:write", "roster:read", "coaches:read"],
    },
}

OPPONENTS = ["Lakeside Owls", "North Fork Comets", "Pine Ridge Bears", "Valley Storm",
             "Harbor Sharks", "Mill Creek Foxes"]
FIELDS = [("Memorial Park Field 2", "14 Park Ave"), ("Riverside Diamond", "300 River Rd"),
          ("Central School Field", "9 School St")]


def _team(prefix: str, name: str, age: str, players: list[str], coaches: list[str]) -> dict:
    pl = [{"id": f"{prefix}-p{i}", "firstName": n, "jersey": 2 + 3 * i,
           "guardianEmail": f"{n.lower()}.family@example.com", "guardianPhone": f"555-01{i:02d}"}
          for i, n in enumerate(players, 1)]
    co = [{"id": f"{prefix}-k{i}", "name": n, "role": "head coach" if i == 1 else "assistant"}
          for i, n in enumerate(coaches, 1)]
    games = []
    for i in range(1, 13):
        venue = FIELDS[i % len(FIELDS)]
        done = i <= 4
        games.append({"id": f"{prefix}-g{i}", "startsAt": f"2030-04-{1 + i * 2:02d}T{9 + i % 5:02d}:00",
                      "opponent": OPPONENTS[i % len(OPPONENTS)],
                      "status": "final" if done else "scheduled",
                      "score": f"{3 + i % 4}-{2 + i % 3}" if done else None,
                      "venue": {"name": venue[0], "address": venue[1]},
                      "coach_id": co[0]["id"]})
    payments = [{"id": f"{prefix}-f{i}", "day": f"2030-02-{20 + i:02d}", "total": 150 * (i + 1)}
                for i in range(1, 8)]
    return {"id": prefix, "name": name, "ageGroup": age, "players": pl, "coaches": co,
            "games": games, "payments": payments}


def teams() -> dict:
    return {
        "hawks": _team("hawks", "Eastside Hawks", "12U baseball",
                       ["Ada", "Bo", "Cleo", "Dev", "Esme"], ["Rin", "Sol"]),
        "rockets": _team("rockets", "Riverbend Rockets", "10U softball",
                         ["Ivo", "June", "Kai", "Lux"], ["Mara", "Nico"]),
    }


CAPABILITIES = {
    "read-schedule": ("Query the game schedule and scores with GraphQL", ["schedule", "scores", "game times"]),
    "postpone-game": ("Postpone a game (postponeGame mutation)", ["postpone", "rain", "weather"]),
    "game-webhooks": ("Signed webhooks when a game changes", ["notify", "webhook", "notified", "event", "when a"]),
    "fee-payments": ("Registration fee payments", ["fees", "payments", "dues"]),
    "audit-export": ("Audit trail of every app call", ["audit", "who accessed", "log"]),
}

GAPS = {
    "live-scoring": {"title": "Live pitch-by-pitch scoring stream", "words": ["live", "pitch-by-pitch", "real time", "during the game", "stream"],
                     "asking": 8, "weeks": 6, "risk": "fan-out load on game nights"},
    "bulk-export": {"title": "Asynchronous season export for whole leagues", "words": ["export", "bulk", "whole league", "warehouse", "end of season"],
                    "asking": 4, "weeks": 4, "risk": "large reads competing with game-day traffic"},
    "sandbox-team": {"title": "Self-serve sandbox team with seeded games", "words": ["sandbox", "test team", "try", "staging"],
                     "asking": 9, "weeks": 3, "risk": "abuse of free teams"},
    "player-stats": {"title": "Per-player season stats in the schema", "words": ["stats", "batting", "average", "statistics"],
                     "asking": 6, "weeks": 5, "risk": "stats about minors need a guardian consent model"},
}

SAMPLE_REQUESTS = [
    "We want to show a live pitch-by-pitch feed on our streaming app during the game.",
    "Can we get notified when a game is postponed so we can update the snack schedule?",
    "Our league needs an end of season export of every team into our warehouse.",
    "Is there a test team we can try against before a coach installs us?",
]
