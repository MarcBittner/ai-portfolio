"""Made-up episode, cast and takes. No real production data."""

EPISODE = "The Lantern Ledger, episode 3 (made up)"

CAST = {
    "nora": {"name": "Nora Quill", "must": ["green coat", "scar left cheek"]},
    "ives": {"name": "Ives Marlow", "must": ["grey hat", "round glasses"]},
}

# id, scene line, storyboard seconds, characters, caption
SHOTS = [
    ("SH010", "Harbour at night, slow push in", 4.0, [], ""),
    ("SH020", "Nora finds the ledger", 3.0, ["nora"], "This page was torn out."),
    ("SH030", "Ives in the doorway", 2.5, ["ives"], "You should not be here."),
    ("SH040", "Close on Nora", 2.0, ["nora"],
     "And yet somebody wanted very much for me to find it tonight, didn't they?"),
    ("SH050", "The lantern tips over", 1.5, [], ""),
    ("SH060", "Both run along the pier", 4.0, ["nora", "ives"], "The boat! Go, go!"),
    ("SH070", "Ives holds up the key", 3.0, ["ives"], "It was in my pocket all along."),
    ("SH080", "Title card: who took page nine?", 3.5, [], "Who took page nine?"),
]

NORA, IVES = ["green coat", "scar left cheek"], ["grey hat", "round glasses"]


def _take(seconds, lufs, subject_x, seen, cost, width=1920, height=1080, fps=24):
    return {"seconds": seconds, "lufs": lufs, "subject_x": subject_x, "seen": seen, "cost": cost,
            "width": width, "height": height, "fps": fps}


# Two takes per shot: prompt version A (in use) and B (proposed). The values stand in for what
# a media probe and a vision check would report.
TAKES = {
    "SH010": {"A": _take(5.0, -14.2, 0.50, [], 0.80), "B": _take(4.0, -13.8, 0.52, [], 1.10)},
    "SH020": {"A": _take(3.0, -14.5, 0.48, ["scar left cheek"], 0.60), "B": _take(3.2, -14.1, 0.50, NORA, 0.90)},
    "SH030": {"A": _take(2.5, -19.5, 0.74, IVES, 0.55), "B": _take(2.5, -18.9, 0.71, IVES, 0.85)},
    "SH040": {"A": _take(2.0, -14.0, 0.50, NORA, 0.40), "B": _take(2.1, -14.3, 0.50, NORA, 0.70)},
    "SH050": {"A": _take(1.5, -9.5, 0.55, [], 0.35), "B": _take(1.5, -13.6, 0.55, [], 0.50, fps=30)},
    "SH060": {"A": _take(4.1, -14.4, 0.50, NORA + IVES, 1.20),
              "B": _take(4.0, -14.0, 0.50, NORA + ["grey hat"], 1.60)},
    "SH070": {"A": _take(2.2, -13.9, 0.45, IVES, 0.65), "B": _take(3.0, -14.2, 0.47, IVES, 0.95)},
    "SH080": {"A": _take(3.5, -14.0, 0.50, [], 0.20, width=1280, height=720), "B": _take(3.5, -14.0, 0.50, [], 0.30)},
}

PLATFORMS = {
    "youtube": {"name": "YouTube 16:9", "lufs": -14.0, "vertical": False, "cps": 20},
    "tiktok": {"name": "TikTok 9:16", "lufs": -14.0, "vertical": True, "cps": 17},
    "steam": {"name": "Store page trailer 16:9", "lufs": -16.0, "vertical": False, "cps": 20},
}
