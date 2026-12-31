"""Writes eval/briefs.json: 30 briefs and, for each, who fits.

The lists come from the niche each made-up creator was given and the conditions written below. They were
committed before any ranking code existed. Run from the project folder: python eval/write_briefs.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from shortlist.data import make  # noqa: E402

# (text, niches that fit, country, min share %, topic, top fee, rival, leave out, min adults %)
B = [
    ("We sell grippy shoes for off-road racing. We want people who run in hills and woods. Reach people in the US. Up to $4,000 each.", ["trail"], "US", 40, "Running", 4000, None, [], 0),
    ("Launching a fast road racing shoe. We need runners chasing a personal best over 26 miles. Audience in the United Kingdom, at most $6,000 per creator.", ["marathon"], "GB", 40, "Running", 6000, None, [], 0),
    ("Our app coaches complete novices to their first 5k. Find friendly people who have only just taken up jogging. US audience, $3,000 cap each.", ["beginner"], "US", 40, "Running", 3000, None, [], 0),
    ("A dairy free cheese. Creators should cook without animal ingredients. Audience in the US. Fee up to $5,000.", ["vegan"], "US", 40, "Cooking", 5000, None, [], 0),
    ("A discount grocer wants cooks who feed themselves on very little money. UK audience, up to $7,000 each, no creator who posts about alcohol.", ["cheap"], "GB", 35, "Cooking", 7000, None, ["alcohol"], 0),
    ("A basket style fryer for busy parents who need quick suppers for the whole household. US, up to $6,000. Skip anyone who promoted a meal kit in the last 6 months.", ["family"], "US", 40, "Cooking", 6000, "meal kits", [], 0),
    ("A perfume free moisturiser for easily irritated, reactive faces. UK audience. Up to $6,000 per creator.", ["sensitive"], "GB", 35, "Skincare", 6000, None, [], 0),
    ("A spot treatment for people who break out. US audience, $5,000 cap, at least 80% of followers over 18.", ["acne"], "US", 40, "Skincare", 5000, None, [], 80),
    ("A new face SPF. We want people who care about protecting skin from UV rays. Audience in the US, up to $9,000. No one who did a skincare deal in the last 6 months.", ["sunscreen"], "US", 40, "Skincare", 9000, "skincare", [], 0),
    ("A budgeting app for university students. US audience, up to $4,000 each. Nobody who posts about gambling.", ["student"], "US", 40, "Money", 4000, None, ["gambling"], 80),
    ("A low cost investment account for people building wealth slowly over decades. US audience, $8,000 cap.", ["investing"], "US", 40, "Money", 8000, None, ["gambling"], 80),
    ("A free debt advice service. Creators who are working their way out of money they owe. UK audience, up to $9,000.", ["debt"], "GB", 35, "Money", 9000, None, ["gambling"], 80),
    ("A calm farming and village life video game. We want players who like gentle, stress free titles. US audience, $6,000 maximum.", ["cozy"], "US", 40, "Gaming", 6000, None, [], 0),
    ("A gaming mouse made for competitive first person shooting. US audience, up to $10,000, no creator who promoted gaming hardware in the last 6 months.", ["shooter"], "US", 40, "Gaming", 10000, "gaming hardware", [], 0),
    ("Computer cases for people who assemble their own machines. Germany audience, up to $9,000.", ["pcbuild"], "DE", 30, "Gaming", 9000, None, [], 0),
    ("A plant food for people who keep greenery indoors. US audience, up to $4,000.", ["houseplants"], "US", 40, "Home and garden", 4000, None, [], 0),
    ("Seed kits for growing your own food in small outdoor spaces. UK audience, $8,000 cap.", ["vegpatch"], "GB", 35, "Home and garden", 8000, None, [], 0),
    ("A cordless drill for people fixing up their own house. US, up to $7,000 per creator.", ["renovation"], "US", 40, "Home and garden", 7000, None, [], 0),
    ("A white noise machine for parents of very young babies. US audience, $6,000 cap, followers mostly adults, at least 85%.", ["newborn"], "US", 40, "Parenting", 6000, None, [], 85),
    ("Washable crayons for children aged one to three. US, up to $8,000.", ["toddler"], "US", 40, "Parenting", 8000, None, [], 0),
    ("A lightweight tent and camp gear shop. We want people who sleep outdoors or live in a van. US audience, up to $7,000.", ["camping"], "US", 40, "Travel", 7000, None, [], 0),
    ("A travel backpack for people going a long way on very little. Audience in Australia, up to $10,000.", ["backpacking"], "AU", 30, "Travel", 10000, None, [], 0),
    ("Energy gels for long hilly races off the tarmac. US audience, $10,000 cap, nobody who posts about diet products.", ["trail"], "US", 35, "Running", 10000, None, ["diet products"], 0),
    ("A kids' water bottle for packed school meals. US, up to $8,000.", ["lunchbox"], "US", 35, "Parenting", 8000, None, [], 0),
    ("Plant based protein mince. We want cooks who leave out meat and dairy. US audience, up to $12,000.", ["vegan"], "US", 35, "Cooking", 12000, None, [], 0),
    ("A family hotel chain with pools. Parents who travel with children. US audience, up to $12,000.", ["familytrip"], "US", 35, "Travel", 12000, None, [], 0),
    ("A headset for tactical online shooters. US audience, $12,000 maximum.", ["shooter"], "US", 35, "Gaming", 12000, None, [], 0),
    ("Self watering pots for people whose houseplants keep dying. US audience, up to $9,000.", ["houseplants"], "US", 35, "Home and garden", 9000, None, [], 0),
    ("A savings account for first year students who run out before term ends. US audience, up to $9,000, no one who posts about gambling.", ["student"], "US", 35, "Money", 9000, None, ["gambling"], 75),
    ("An easy running plan subscription for people who have never exercised. Canada audience, up to $12,000.", ["beginner"], "CA", 30, "Running", 12000, None, [], 0),
]


def fits(c: dict, niches, country, share, fee, rival, leave_out, adults, topic) -> bool:
    return (
        c["niche"] in niches
        and topic in c["topics"]
        and c["audience"].get(country, 0) >= share
        and c["fee"] <= fee
        and c["adults"] >= adults
        and not (rival and any(p["category"] == rival and p["months_ago"] <= 6 for p in c["paid"]))
        and not any(p["flag"] in leave_out for p in c["posts"])
    )


def main() -> None:
    creators = make()
    out = []
    for n, (text, niches, country, share, topic, fee, rival, leave_out, adults) in enumerate(B, 1):
        out.append(
            {
                "n": n,
                "brief": text,
                "conditions": {
                    "country": country,
                    "min_share": share,
                    "topic": topic,
                    "max_fee": fee,
                    "rival": rival,
                    "leave_out": leave_out,
                    "min_adults": adults,
                },
                "fitting": sorted(c["handle"] for c in creators if fits(c, niches, country, share, fee, rival, leave_out, adults, topic)),
            }
        )
    (Path(__file__).parent / "briefs.json").write_text(json.dumps(out, indent=1) + "\n")
    print(len(out), "briefs; fitting per brief:", [len(b["fitting"]) for b in out])


if __name__ == "__main__":
    main()
