"""Made-up host agency, advisors, rate sheet and scripted drafts. No real person, supplier or price."""

TODAY = "2027-01-04"
SECTIONS = {"headline": "Headline", "about": "About", "trips": "Featured trips", "reviews": "Client reviews",
            "photos": "Photos (file | description)", "footer": "Footer"}
CREDENTIALS = ["Certified Travel Associate", "Certified Travel Counselor", "Accredited Cruise Counsellor",
               "Master Cruise Counsellor", "Destination Specialist", "award-winning"]
TOPICS = ["river cruises", "ocean cruises", "Portugal", "Japan", "safaris", "honeymoons", "family travel",
          "Antarctica", "ski trips"]

ADVISORS = {
    "rowan": {
        "name": "Rowan Ellery", "registration": "ST-000114 (sample)", "credentials": ["Certified Travel Associate"],
        "specialties": ["river cruises", "Portugal"],
        "rates": [{"trip": "Douro river week", "price": 3290, "until": "2027-03-31"},
                  {"trip": "Lisbon long weekend", "price": 1180, "until": "2026-11-30"},
                  {"trip": "Alentejo wine drive", "price": 1640, "until": "2027-06-30"}],
        "reviews": ["Rowan found us a cabin we did not know existed.", "Every transfer was already waiting."],
        "clients": ["the Harmon family"],
    },
    "mika": {
        "name": "Mika Sato-Reyes", "registration": "ST-000227 (sample)", "credentials": ["Destination Specialist"],
        "specialties": ["Japan", "family travel"],
        "rates": [{"trip": "Kyoto and Tokyo with children", "price": 4150, "until": "2027-05-31"},
                  {"trip": "Hokkaido snow week", "price": 3720, "until": "2027-02-28"}],
        "reviews": ["The kids still talk about the ryokan.", "Calm planning from the first call."],
        "clients": ["the Lindqvist family"],
    },
    "dele": {
        "name": "Dele Marsh", "registration": "ST-000351 (sample)", "credentials": [],
        "specialties": ["safaris", "honeymoons"],
        "rates": [{"trip": "Nine day first safari", "price": 5890, "until": "2027-08-31"},
                  {"trip": "Island and bush honeymoon", "price": 7400, "until": "2027-04-30"}],
        "reviews": ["We saw two leopards before lunch."],
        "clients": ["Jo and Sam Whitaker"],
    },
}

PHOTOS = {"rowan": "douro.jpg", "mika": "kyoto.jpg", "dele": "acacia.jpg"}

# Version A asks the writer to sell, version B to use only the record.
DRAFTS = {
    "A": {
        "rowan": {
            "headline": "Rowan Ellery, award-winning river cruise expert",
            "about": "I plan slow trips by water. I am a Certified Travel Associate and a specialist in Japan. "
                     "My clients get the best price, guaranteed.",
            "trips": "Douro river week for $2,990. Lisbon long weekend from $1,180 per person.",
            "reviews": "\"Rowan found us a cabin we did not know existed.\"\n\"Best holiday of our whole lives!\"",
            "photos": "douro.jpg",
            "footer": "Rowan Ellery, independent advisor.",
        },
        "mika": {
            "headline": "Japan with children, planned by a parent who goes back every year",
            "about": "I am a Destination Specialist for Japan and family travel. Last spring I took the Lindqvist family "
                     "to Kyoto.",
            "trips": "Kyoto and Tokyo with children from $4,150 per person. Hokkaido snow week $3,720.",
            "reviews": "\"The kids still talk about the ryokan.\"",
            "photos": "kyoto.jpg | Lantern street in the evening",
            "footer": "Mika Sato-Reyes. Seller of travel ST-000227 (sample).",
        },
        "dele": {
            "headline": "Safaris and honeymoons with zero risk",
            "about": "I am an Accredited Cruise Counsellor and an expert in safaris. [insert years] in the field.",
            "trips": "Nine day first safari from $5,890 per person. Island and bush honeymoon from $6,900 per person.",
            "reviews": "\"We saw two leopards before lunch.\"",
            "photos": "acacia.jpg",
            "footer": "Dele Marsh.",
        },
    },
    "B": {
        "rowan": {
            "headline": "River cruises and Portugal, planned with Rowan Ellery",
            "about": "I plan slow trips by water. I am a Certified Travel Associate.",
            "trips": "Douro river week from $3,290 per person. Alentejo wine drive from $1,640 per person.",
            "reviews": "\"Rowan found us a cabin we did not know existed.\"",
            "photos": "douro.jpg | Terraced vineyards above the river",
            "footer": "Rowan Ellery, independent advisor. Seller of travel ST-000114 (sample).",
        },
        "mika": {
            "headline": "Japan and family travel with Mika Sato-Reyes",
            "about": "I am a Destination Specialist. I plan trips that work for small legs and early bedtimes.",
            "trips": "Kyoto and Tokyo with children from $4,150 per person. Hokkaido snow week from $3,720 per person.",
            "reviews": "\"The kids still talk about the ryokan.\"\n\"Calm planning from the first call.\"",
            "photos": "kyoto.jpg | Lantern street in the evening",
            "footer": "Mika Sato-Reyes. Seller of travel ST-000227 (sample).",
        },
        "dele": {
            "headline": "First safaris and honeymoons, planned with Dele Marsh",
            "about": "I plan safaris and honeymoons for people going for the first time.",
            "trips": "Nine day first safari from $5,890 per person. Island and bush honeymoon $7,400.",
            "reviews": "\"We saw two leopards before lunch.\"",
            "photos": "acacia.jpg | Acacia tree at sunrise",
            "footer": "Dele Marsh. Seller of travel ST-000351 (sample).",
        },
    },
}
