FEEDS = {
    "clean": {"title": "Normal day", "blurb": "A regular batch of closed sales.",
              "seed": 10, "gen": {}},
    "duplicates": {"title": "Duplicate listings", "blurb": "30% of rows arrive twice from a re-sent file.",
                   "seed": 11, "gen": {"dup": 0.3}},
    "units": {"title": "Source switches to square metres", "blurb": "One feed starts sending living area in m2.",
              "seed": 12, "gen": {"sqm": True}},
    "nulls": {"title": "Bedroom field breaks", "blurb": "An upstream change leaves bedrooms empty on 35% of sales.",
              "seed": 13, "gen": {"null_beds": 0.35}},
    "mix": {"title": "Sales shift to the top area", "blurb": "60% of this batch comes from the priciest area.",
            "seed": 14, "gen": {"mix": {"N1": 0.1, "N2": 0.1, "N3": 0.2, "N4": 0.6}}},
    "market": {"title": "Market moves up 18%", "blurb": "Inputs look normal but prices rose.",
               "seed": 15, "gen": {"price_mult": 1.18}},
}

CANDIDATES = {
    "condition": {"title": "Prototype: add a photo-derived condition score",
                  "blurb": "Condition is known at valuation time.",
                  "feats": ["ln_sqft", "beds", "age", "hood_N2", "hood_N3", "hood_N4", "condition"], "hoods": None},
    "leaky": {"title": "Prototype: use the listing price as a feature",
              "blurb": "Accuracy looks superb.",
              "feats": ["ln_sqft", "beds", "age", "hood_N2", "hood_N3", "hood_N4", "ln_list_price"], "hoods": None},
    "three_areas": {"title": "Prototype: condition score, trained without the smallest area",
                    "blurb": "Fewer sales to learn from, so the top area was left out of training.",
                    "feats": ["ln_sqft", "beds", "age", "hood_N2", "hood_N3", "hood_N4", "condition"],
                    "hoods": ["N1", "N2", "N3"]},
}
