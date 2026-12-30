"""Invented client: Harbor Lane Drinks, its in-house studio and its agency."""

WORKFLOWS = [
    {"id": "social", "name": "Social ad variants", "team": "Social", "hours": 46, "repeat": 5, "risk": 2, "data_ready": True,
     "stance": "champion", "who": "Head of social", "worry": "volume", "pilot_weeks": 0, "owner": True, "metric": True,
     "measure": "variants approved on first review", "gap": "Batch review of 50 variants on one screen"},
    {"id": "banners", "name": "Retail banner resizing", "team": "Shopper", "hours": 30, "repeat": 5, "risk": 1, "data_ready": True,
     "stance": "neutral", "who": "Shopper lead", "worry": "quality", "pilot_weeks": 14, "owner": False, "metric": False,
     "measure": "hours from final art to all sizes", "gap": "Retailer size rules as a checkable preset"},
    {"id": "local", "name": "Market localisation", "team": "Regional", "hours": 38, "repeat": 4, "risk": 3, "data_ready": False,
     "stance": "neutral", "who": "Regional marketing director", "worry": "legal", "pilot_weeks": 9, "owner": True, "metric": False,
     "measure": "days from master ad to every market", "gap": "Required legal lines per market, enforced"},
    {"id": "concepts", "name": "Brief to first concepts", "team": "Creative", "hours": 22, "repeat": 3, "risk": 3, "data_ready": True,
     "stance": "blocker", "who": "Executive creative director", "worry": "craft", "pilot_weeks": 0, "owner": True, "metric": True,
     "measure": "days from brief to three routes", "gap": "Show which brief line each route answers"},
    {"id": "report", "name": "Performance read-outs", "team": "Media", "hours": 14, "repeat": 4, "risk": 2, "data_ready": False,
     "stance": "champion", "who": "Media lead", "worry": "data", "pilot_weeks": 0, "owner": True, "metric": True,
     "measure": "days from campaign end to read-out", "gap": "Import results by creative version"},
    {"id": "film", "name": "Hero TV film", "team": "Brand", "hours": 18, "repeat": 1, "risk": 5, "data_ready": True,
     "stance": "champion", "who": "Chief marketing officer", "worry": "visibility", "pilot_weeks": 0, "owner": True, "metric": True,
     "measure": "rounds of animatic feedback", "gap": "Consent and rights record for generated likenesses"},
]
