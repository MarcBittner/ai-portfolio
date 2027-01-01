"""Sets the color, size and wall limits from the 24 pieces of the "limits" set and their hand judgments.

Each limit is the middle of the widest gap that gives the fewest errors on those pieces. The plain color
comparison gets its own limits the same way.

    PYTHONPATH=src python tools/set_limits.py
"""

import json

from factcheck import release
from factcheck.color import ciede2000, hex_linear, lab_of_hex, lab_of_linear
from factcheck.pictures import LUMA, without_light

S = release.SHEETS["today"]
FABRIC_Y = float(LUMA @ hex_linear(S["fabric"]["swatch"]))
IDS = [i for i, p in release.PIECES.items() if p["kind"] == "picture" and p["set"] == "limits"]


def best(right: list[float], wrong: list[float]) -> float:
    values = sorted(right + wrong)
    cuts = [(a + b) / 2 for a, b in zip(values, values[1:])]
    errors = {c: sum(v > c for v in right) + sum(v <= c for v in wrong) for c in cuts}
    widest = max((c for c in cuts if errors[c] == min(errors.values())),
                 key=lambda c: min(abs(c - v) for v in values))
    print("  right", [round(v, 3) for v in sorted(right)], "\n  wrong", [round(v, 3) for v in sorted(wrong)])
    print("  limit", round(widest, 3), "errors", errors[widest])
    return round(widest, 3)


def main() -> None:
    # what is wrong with each piece of the set, by construction of the render script
    wrong = {"fabric": {"pic03", "pic04", "pic09"}, "legs": {"pic07"}, "size": {"pic08"}, "wall": {"pic11"}}
    measured = {i: release.measure(i) for i in IDS}
    out = {"spread": 12.0}
    print("wall")
    have = [i for i in IDS if measured[i]["wall_disagrees"] is not None]
    out["wall"] = best([measured[i]["wall_disagrees"] for i in have if i not in wrong["wall"]],
                       [measured[i]["wall_disagrees"] for i in wrong["wall"]])
    for part in ("fabric", "legs"):
        ids = [i for i in IDS if measured[i][part] is not None and i not in wrong["wall"]]
        for key, value in ((part, lambda m, p: without_light(m[p], m["light"], m["fabric"], FABRIC_Y)), ("plain_" + part, lambda m, p: m[p])):
            print(key)
            score = {i: ciede2000(lab_of_linear(value(measured[i], part)), lab_of_hex(S[part]["swatch"]), kl=2)
                     for i in ids}
            out[key] = best([v for i, v in score.items() if i not in wrong[part]],
                            [v for i, v in score.items() if i in wrong[part]])
    ratios = {}
    for i in IDS:
        reading = release.READINGS[i]
        if release.PIECES[i]["recipe"] == "front" and reading["view"] == "front":
            left, top, r, bottom = reading["sofa"]
            ratios[i] = (r - left) * 1200 / ((bottom - top) * 900) / (S["width_in"] / S["height_in"])
    fine = sorted(v for i, v in ratios.items() if i not in wrong["size"])
    out["front_factor"] = round(fine[len(fine) // 2], 4)
    print("size")
    off = {i: abs(v / out["front_factor"] - 1) for i, v in ratios.items()}
    out["size"] = best([v for i, v in off.items() if i not in wrong["size"]],
                       [v for i, v in off.items() if i in wrong["size"]])
    (release.DATA / "limits.json").write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    print(out)


if __name__ == "__main__":
    main()
