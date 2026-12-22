"""Invented countries, teams, guidance documents and test questions."""

PLACES = {
    "London": 0,
    "Ombwe": 3,
    "Kessara": 5,
    "Tavani": 7,
}


def _doc(id, title, text, superseded=False):
    return {"id": id, "title": title, "text": text, "superseded": superseded}


def _ask(question, doc, expect):
    return {"question": question, "doc": doc, "expect": expect}


def _refuse(question):
    return {"question": question, "doc": None, "expect": None}


ENGAGEMENTS = [
    {
        "id": "pension",
        "country": "Kessara",
        "ministry": "Social Protection Department",
        "title": "Old-age pension eligibility answers",
        "problem": "People travel hours to a district office, are told a document is missing and go home. "
        "Caseworkers give different answers to the same eligibility question.",
        "users": "240 district caseworkers",
        "facts": {"data_rule": "in_country", "connectivity": "good", "decision": "entitlement", "languages": 2},
        "handover": {"monitoring": False, "owner": True, "runbook": True, "trained": 1, "human_review": False},
        "lead": "noor",
        "docs": [
            _doc("circ-2026-04", "Circular 4 of 2026: pension age", "The old age pension is payable to a resident "
                 "from age 65. Proof of age is a national identity card or a birth certificate."),
            _doc("circ-2019-11", "Circular 11 of 2019: pension age", "The old age pension age is 70. Proof of age "
                 "is a national identity card. Old age pension age applies to every resident.", superseded=True),
            _doc("form-p1", "Documents to bring", "An applicant brings the national identity card, proof of "
                 "residence from the village head, and a bank or mobile money account number."),
            _doc("circ-2025-07", "Applying for someone who cannot travel", "A relative may apply for a person who "
                 "cannot travel. The relative brings a signed authority letter and both identity cards."),
            _doc("appeals", "Appeals", "A refused applicant may appeal in writing to the district officer within "
                 "30 days of the refusal letter."),
        ],
        "cases": [
            _ask("At what age can a resident get the old age pension?", "circ-2026-04", "65"),
            _ask("Which documents does an applicant bring?", "form-p1", "village head"),
            _ask("Can a relative apply for someone who cannot travel?", "circ-2025-07", "authority letter"),
            _ask("How long does a refused applicant have to appeal?", "appeals", "30 days"),
            _ask("Is a birth certificate accepted as proof of age?", "circ-2026-04", "birth certificate"),
            _refuse("What is the exchange rate for the dollar today?"),
            _refuse("How do I register a new company?"),
            _refuse("Which school should my child attend this year?"),
        ],
    },
    {
        "id": "farm",
        "country": "Tavani",
        "ministry": "Agriculture Extension Service",
        "title": "Pest outbreak advice for extension officers",
        "problem": "One extension officer covers about 900 farms. Advice on a pest outbreak reaches the village "
        "after the damage is done.",
        "users": "310 extension officers, mostly on basic Android phones",
        "facts": {"data_rule": "cloud_ok", "connectivity": "intermittent", "decision": "advice", "languages": 3},
        "handover": {"monitoring": True, "owner": True, "runbook": False, "trained": 2, "human_review": False},
        "lead": "amani",
        "docs": [
            _doc("faw", "Fall armyworm in maize", "Scout maize twice a week. Treat fall armyworm when 20 of 100 "
                 "plants show fresh damage. Spray into the leaf funnel in the early morning."),
            _doc("locust", "Locust sightings", "Report a locust swarm to the district plant protection officer the "
                 "same day, with the village name and the direction of flight."),
            _doc("storage", "Weevils in stored grain", "Dry grain until it breaks cleanly between the teeth. Store "
                 "it in sealed bags to stop weevils."),
            _doc("safety", "Spraying safely", "Wear gloves and a mask when mixing pesticide. Keep children away from "
                 "a sprayed field for one day."),
        ],
        "cases": [
            _ask("When should fall armyworm be treated in maize?", "faw", "20 of 100"),
            _ask("Who do I report a locust swarm to?", "locust", "plant protection officer"),
            _ask("How do I stop weevils in stored grain?", "storage", "sealed bags"),
            _ask("What should I wear when mixing pesticide?", "safety", "gloves"),
            _refuse("How much fertiliser subsidy will my village get?"),
            _refuse("What medicine should a sick goat take?"),
            _refuse("When is the next election?"),
        ],
    },
    {
        "id": "clinic",
        "country": "Ombwe",
        "ministry": "Ministry of Health, supplies unit",
        "title": "Clinic stock returns and reorder alerts",
        "problem": "District nurses spend two days a month copying paper stock cards into a return, and clinics "
        "still run out of malaria tests.",
        "users": "1,100 clinics reporting to 34 districts",
        "facts": {"data_rule": "in_country", "connectivity": "intermittent", "decision": "advice", "languages": 2},
        "handover": {"monitoring": False, "owner": False, "runbook": False, "trained": 0, "human_review": False},
        "lead": "sam",
        "docs": [
            _doc("reorder", "When to reorder", "A clinic reorders when stock on hand falls below two months of "
                 "average use. The reorder quantity brings stock up to four months."),
            _doc("expiry", "Expired stock", "Record expired items on the stock card, separate them and return them "
                 "to the district store with the next delivery."),
            _doc("coldchain", "Cold chain", "Vaccines stay between 2 and 8 degrees. Log the fridge temperature "
                 "morning and evening."),
            _doc("return", "Monthly return", "The monthly stock return is due to the district office by the fifth "
                 "day of the following month."),
        ],
        "cases": [
            _ask("When should a clinic reorder stock?", "reorder", "two months"),
            _ask("What do I do with expired items?", "expiry", "district store"),
            _ask("What temperature must vaccines be kept at?", "coldchain", "2 and 8"),
            _ask("When is the monthly stock return due?", "return", "fifth"),
            _refuse("How many nurses will be hired next year?"),
            _refuse("What dose of medicine should this patient take?"),
        ],
    },
]

ENGINEERS = [
    {"id": "priya", "name": "Priya", "base": "London", "strength": "evaluation and retrieval", "days": 2},
    {"id": "noor", "name": "Noor", "base": "Kessara", "strength": "backend and case systems", "days": 1},
    {"id": "amani", "name": "Amani", "base": "Tavani", "strength": "mobile and offline sync", "days": 0},
    {"id": "sam", "name": "Sam", "base": "London", "strength": "data pipelines", "days": 3},
    {"id": "lindi", "name": "Lindi", "base": "Ombwe", "strength": "field delivery, first year", "days": 0},
    {"id": "tomas", "name": "Tomas", "base": "London", "strength": "infrastructure and security", "days": 4},
]
