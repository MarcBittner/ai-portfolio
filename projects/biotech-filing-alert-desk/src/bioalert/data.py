"""Synthetic therapeutics universe: entities with dated aliases, raw items, and the gold labels the eval scores against."""

# (alias, entity id, valid from, valid to) -- None means open ended. Dates are ISO strings.
ENTITIES = {
    "ent-veridian": "Veridian Therapeutics",
    "ent-norwick": "Norwick Oncology",
    "ent-palisade": "Palisade Genetics",
    "ent-calder-bio": "Calder Bio",
    "ent-calder-logics": "Calder Biologics",
    "ent-mirabel": "Mirabel Pharma",
    "ent-sundial": "Sundial Neuro",
    "ent-orrin": "Orrin Cardio",
    "ent-tessel": "Tessel Immunology",
}
TICKERS = {"ent-veridian": "VRDX", "ent-norwick": "NRWK", "ent-palisade": "PLSD", "ent-calder-bio": "CLDR",
           "ent-calder-logics": "CLDB", "ent-mirabel": "MRBL", "ent-sundial": "SNDL", "ent-orrin": "ORRN", "ent-tessel": "TSSL"}
RENAME = "2026-03-01"
ACQUIRED = "2026-05-15"
ALIASES = [
    ("Halcyon Biosciences", "ent-veridian", None, RENAME), ("Halcyon", "ent-veridian", None, RENAME), ("HLCN", "ent-veridian", None, RENAME),
    ("Veridian Therapeutics", "ent-veridian", RENAME, None), ("Veridian", "ent-veridian", RENAME, None), ("VRDX", "ent-veridian", RENAME, None),
    ("Norwick Oncology", "ent-norwick", None, None), ("Norwick", "ent-norwick", None, None), ("NRWK", "ent-norwick", None, None),
    ("Palisade Genetics", "ent-palisade", None, ACQUIRED), ("Palisade", "ent-palisade", None, ACQUIRED), ("PLSD", "ent-palisade", None, ACQUIRED),
    ("Palisade Genetics", "ent-norwick", ACQUIRED, None), ("Palisade", "ent-norwick", ACQUIRED, None),
    ("Calder Bio", "ent-calder-bio", None, None), ("CLDR", "ent-calder-bio", None, None), ("Calder", "ent-calder-bio", None, None),
    ("Calder Biologics", "ent-calder-logics", None, None), ("CLDB", "ent-calder-logics", None, None), ("Calder", "ent-calder-logics", None, None),
    ("Mirabel Pharma", "ent-mirabel", None, None), ("Mirabel", "ent-mirabel", None, None), ("MRBL", "ent-mirabel", None, None),
    ("Sundial Neuro", "ent-sundial", None, None), ("Sundial", "ent-sundial", None, None), ("SNDL", "ent-sundial", None, None),
    ("Orrin Cardio", "ent-orrin", None, None), ("Orrin", "ent-orrin", None, None), ("ORRN", "ent-orrin", None, None),
    ("Tessel Immunology", "ent-tessel", None, None), ("Tessel", "ent-tessel", None, None), ("TSSL", "ent-tessel", None, None),
]

# Illustrative codes, not a real terminology.
INDICATIONS = {
    "non-small cell lung cancer": "ONC-101", "pancreatic cancer": "ONC-112", "plaque psoriasis": "DRM-204",
    "retinitis pigmentosa": "OPH-310", "major depressive disorder": "NEU-402", "heart failure": "CAR-501",
    "ulcerative colitis": "GAS-603",
}

_BOILER = "Form 8-K, Item 8.01 Other Events. "
ITEMS = [
    ("pr-halcyon-hold", "press_release", "wire", "2026-02-12T13:00Z",
     "Halcyon Biosciences (HLCN) announced that the FDA has placed a clinical hold on the Phase 1 trial of HCN-77 in ulcerative colitis "
     "after a serious adverse event in one participant (n=36)."),
    ("pr-mirabel-crl", "press_release", "wire", "2026-02-26T14:00Z",
     "Mirabel Pharma (MRBL) received a Complete Response Letter from the FDA for the NDA for MRB-501 in plaque psoriasis, "
     "citing manufacturing inspection findings. The company will request a Type A meeting."),
    ("sec-mirabel-8k-crl", "sec_filing", "8-K", "2026-02-26T21:00Z",
     _BOILER + "Mirabel Pharma (MRBL) received a Complete Response Letter from the FDA for the NDA for MRB-501 in plaque psoriasis, "
     "citing manufacturing inspection findings. The company will request a Type A meeting."),
    ("pr-orrin-license", "press_release", "wire", "2026-03-05T13:30Z",
     "Orrin Cardio (ORRN) entered a license agreement with Tessel Immunology (TSSL) for ORN-88, a heart failure program. "
     "Orrin receives $30 million upfront."),
    ("pr-ardent-p1", "press_release", "wire", "2026-03-12T15:00Z",
     "Ardent Labs, a privately held company, announced a Phase 1 trial of ARD-5 in ulcerative colitis (n=40)."),
    ("pr-norwick-p2-miss", "press_release", "wire", "2026-03-18T12:00Z",
     "Norwick Oncology (NRWK) reported that the Phase 2 BASALT trial of NRW-310 in pancreatic cancer did not meet its primary endpoint "
     "(n=188, p=0.21). The company will discontinue development of NRW-310."),
    ("pr-calder-offering", "press_release", "wire", "2026-03-30T20:00Z",
     "Calder announced a $75 million underwritten public offering of common stock. Proceeds will fund Phase 2 development."),
    ("pr-mirabel-site", "press_release", "wire", "2026-04-02T14:00Z",
     "Mirabel Pharma opened a second fill-finish facility in Ohio to expand its supply capacity."),
    ("pr-veridian-p3", "press_release", "wire", "2026-04-08T12:05Z",
     "Veridian Therapeutics (VRDX) today announced topline results from the Phase 3 ORCHID-2 trial of VRX-204 in non-small cell lung "
     "cancer. The trial met its primary endpoint of progression-free survival (n=412, p=0.003)."),
    ("sec-veridian-8k-p3", "sec_filing", "8-K", "2026-04-08T13:40Z",
     _BOILER + "On April 8, 2026, Veridian Therapeutics announced topline results from the Phase 3 ORCHID-2 trial of VRX-204 in "
     "non-small cell lung cancer. The trial met its primary endpoint of progression-free survival (n=412, p=0.003)."),
    ("pr-sundial-ceo", "press_release", "wire", "2026-04-14T21:00Z",
     "Sundial Neuro (SNDL) announced that its Chief Executive Officer has resigned effective immediately. The board appointed the "
     "Chief Medical Officer as interim CEO."),
    ("gov-hcn77-lifted", "gov_page", "FDA clinical holds page", "2026-04-20T09:00Z",
     "FDA page update: the clinical hold on the Phase 1 study of HCN-77, sponsored by Halcyon Biosciences, has been lifted."),
    ("sec-calder-going-concern", "sec_filing", "10-Q", "2026-06-02T20:30Z",
     "Calder Bio (CLDR) Form 10-Q: management has concluded there is substantial doubt about the Company's ability to continue as a "
     "going concern within twelve months of the filing date."),
    ("pr-calder-priced", "press_release", "wire", "2026-05-04T21:15Z",
     "Calder Biologics (CLDB) priced a $60 million public offering of common stock at $4.10 per share."),
    ("pr-norwick-acq", "press_release", "wire", "2026-05-15T12:00Z",
     "Norwick Oncology (NRWK) completed its acquisition of Palisade Genetics for $240 million in cash and stock. Palisade Genetics "
     "becomes the gene therapy unit of Norwick."),
    ("call-tessel-q1", "call_transcript", "Q1 earnings call", "2026-05-07T21:00Z",
     "Tessel Immunology (TSSL) Q1 2026 earnings call, transcript.\n"
     "[00:02:10] Speaker 1 (CEO): Thank you all for joining. Enrollment is ahead of plan.\n"
     "[00:07:42] Speaker 2 (CFO): We now expect cash runway into the third quarter of 2027.\n"
     "[00:15:05] Speaker 1 (CEO): We are lowering full-year guidance for launch spending, and we remain on track for the Phase 3 readout."),
    ("pr-sundial-p2", "press_release", "wire", "2026-05-21T12:00Z",
     "Sundial Neuro (SNDL) reported that the Phase 2 SOLSTICE trial of SND-440 in major depressive disorder met its primary endpoint "
     "(n=268, p=0.011)."),
    ("pr-mirabel-approved", "press_release", "wire", "2026-05-28T16:00Z",
     "The FDA approved Mirabel Pharma's MRB-501 for moderate-to-severe plaque psoriasis."),
    ("pr-palisade-dosed", "press_release", "wire", "2026-06-10T13:00Z",
     "Palisade Genetics, the gene therapy unit of Norwick Oncology, dosed the first participant in a Phase 1 trial of PLS-12 in "
     "retinitis pigmentosa (n=24)."),
    ("pr-sundial-enroll", "press_release", "wire", "2026-06-04T12:00Z",
     "Sundial Neuro (SNDL) said enrollment is complete in its depression study, with 268 people randomized across 41 sites."),
    ("pr-tessel-shares", "press_release", "wire", "2026-06-08T21:00Z",
     "Tessel Immunology (TSSL) sold new shares to institutional investors for $50 million."),
    ("gov-norwick-pdufa", "gov_page", "FDA calendar", "2026-06-18T09:00Z",
     "FDA calendar: PDUFA date set for NRW-100, Norwick Oncology's BLA for non-small cell lung cancer, on September 30."),
]

# id -> (entity or None, event, severity, duplicate_of or None, fields)
GOLD = {
    "pr-halcyon-hold": ("ent-veridian", "regulatory_action", "critical", None, {"phase": "Phase 1", "n": "36", "drug": "HCN-77"}),
    "pr-mirabel-crl": ("ent-mirabel", "regulatory_action", "critical", None, {"drug": "MRB-501"}),
    "sec-mirabel-8k-crl": ("ent-mirabel", "regulatory_action", "critical", "pr-mirabel-crl", {"drug": "MRB-501"}),
    "pr-orrin-license": ("ent-orrin", "partnership", "medium", None, {"drug": "ORN-88"}),
    "pr-ardent-p1": (None, "trial_result", "medium", None, {"phase": "Phase 1", "n": "40", "drug": "ARD-5"}),
    "pr-norwick-p2-miss": ("ent-norwick", "trial_result", "critical", None,
                           {"phase": "Phase 2", "n": "188", "p": "p=0.21", "drug": "NRW-310", "outcome": "not_met"}),
    "pr-calder-offering": (None, "financing", "medium", None, {"phase": "Phase 2"}),
    "pr-mirabel-site": ("ent-mirabel", "other", "low", None, {}),
    "pr-veridian-p3": ("ent-veridian", "trial_result", "high", None,
                       {"phase": "Phase 3", "n": "412", "p": "p=0.003", "drug": "VRX-204", "outcome": "met"}),
    "sec-veridian-8k-p3": ("ent-veridian", "trial_result", "high", "pr-veridian-p3",
                           {"phase": "Phase 3", "n": "412", "p": "p=0.003", "drug": "VRX-204", "outcome": "met"}),
    "pr-sundial-ceo": ("ent-sundial", "leadership_change", "high", None, {}),
    "gov-hcn77-lifted": ("ent-veridian", "regulatory_action", "medium", None, {"phase": "Phase 1", "drug": "HCN-77"}),
    "sec-calder-going-concern": ("ent-calder-bio", "financing", "critical", None, {}),
    "pr-calder-priced": ("ent-calder-logics", "financing", "medium", None, {}),
    "pr-norwick-acq": ("ent-norwick", "partnership", "high", None, {}),
    "call-tessel-q1": ("ent-tessel", "guidance", "high", None, {"phase": "Phase 3"}),
    "pr-sundial-p2": ("ent-sundial", "trial_result", "medium", None,
                      {"phase": "Phase 2", "n": "268", "p": "p=0.011", "drug": "SND-440", "outcome": "met"}),
    "pr-mirabel-approved": ("ent-mirabel", "regulatory_action", "high", None, {"drug": "MRB-501"}),
    "pr-palisade-dosed": ("ent-norwick", "trial_result", "medium", None, {"phase": "Phase 1", "n": "24", "drug": "PLS-12"}),
    "pr-sundial-enroll": ("ent-sundial", "trial_result", "medium", None, {}),
    "pr-tessel-shares": ("ent-tessel", "financing", "medium", None, {}),
    "gov-norwick-pdufa": ("ent-norwick", "regulatory_action", "medium", None, {"drug": "NRW-100"}),
}

GROUND_EVAL = [
    ("The Phase 3 trial met its primary endpoint (n=412).", "met its primary endpoint of the Phase 3 trial (n=412, p=0.003)", True),
    ("Enrollment reached 500 patients.", "met its primary endpoint (n=412)", False),
    ("Sales guidance was cut.", "We are lowering full-year guidance", True),
    ("Shares fell 30% on the news.", "The company reported topline results", False),
    ("", "anything", False),
    ("x" * 300, "x", False),
]
