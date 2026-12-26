"""Writes the invented message test: python tools/make_sample.py"""

from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parents[1] / "src" / "enginegate" / "sample.csv"
VIDEOS = ["Nurse to camera", "Price on screen", "Town hall clip", "Cartoon", "Shop owner", "Statistics only"]


def build(people: int = 3000, seed: int = 327) -> str:
    rng = np.random.default_rng(seed)
    video = rng.integers(0, len(VIDEOS) + 1, people)  # 0 is the control group
    age = rng.choice(["18-34", "35-54", "55+"], people, p=[0.38, 0.36, 0.26])
    home = rng.choice(["City", "Rural"], people, p=[0.62, 0.38])
    # The panel has too few older and rural people, so they count for more.
    weight = np.select([age == "18-34", age == "35-54"], [0.72, 0.97], 1.42) * np.where(home == "Rural", 1.3, 0.8)
    weight = np.round(weight * rng.uniform(0.85, 1.15, people), 2)
    before = np.clip(np.round(rng.normal(np.where(home == "Rural", 44, 52), 19)), 0, 100)
    older = age == "55+"
    effect = np.zeros(people)
    effect += (video == 1) * 5.2
    effect += (video == 5) * np.where(older, 7.0, 2.0)
    effect -= (video == 4) * np.where(older, 6.5, 0.0)
    after = np.clip(np.round(0.78 * before + 12 + effect + rng.normal(0, 12, people)), 0, 100)
    lines = ["content,weight,before,after,age,home"]
    for i in range(people):
        name = VIDEOS[video[i] - 1] if video[i] else "control"
        lines.append(f"{name},{weight[i]:.2f},{before[i]:.0f},{after[i]:.0f},{age[i]},{home[i]}")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    OUT.write_text(build())
