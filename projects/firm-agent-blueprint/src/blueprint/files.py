"""Sample matter files for the agent, and closed files with a known answer for checking it."""
import random
from datetime import date, timedelta

TODAY = date(2026, 3, 2)


def doc(provider, kind, amount=None):
    return {"provider": provider, "kind": kind, "amount": amount}


def request(provider, kind, days_ago):
    return {"provider": provider, "kind": kind, "sent": (TODAY - timedelta(days=days_ago)).isoformat()}


SAMPLES = {
    "rivera": {
        "title": "Rivera v. Coastline Freight (rear-end collision)",
        "note": ("Client was taken by Bayside Ambulance to Mercy Ridge Hospital after the collision. "
                 "Follow-up at Cedar Spine Clinic twice a week. MRI done at Harbor Point Imaging on 14 January. "
                 "Says she picks up her medication at Union Street Pharmacy. "
                 "Was referred to Lakeside Orthopedics but never went."),
        "documents": [doc("Bayside Ambulance", "bill", 1850), doc("Mercy Ridge Hospital", "records"),
                      doc("Mercy Ridge Hospital", "bill", 7420), doc("Cedar Spine Clinic", "records"),
                      doc("Union Street Pharmacy", "bill", 312)],
        "requests": [request("Cedar Spine Clinic", "bill", 47), request("Harbor Point Imaging", "records", 12)],
    },
    "okafor": {
        "title": "Okafor v. Grand Arcade (fall on wet floor)",
        "note": ("Fell at the food court. Seen at Northgate Urgent Care the same evening, then physiotherapy at "
                 "Summit Physical Therapy. Knee surgery consult with Lakeside Orthopedics is booked."),
        "documents": [doc("Northgate Urgent Care", "records"), doc("Northgate Urgent Care", "bill", 640),
                      doc("Summit Physical Therapy", "records")],
        "requests": [request("Summit Physical Therapy", "bill", 8), request("Lakeside Orthopedics", "records", 38)],
    },
    "lindqvist": {
        "title": "Lindqvist v. Mora (side impact, complete file)",
        "note": "Treated at Mercy Ridge Hospital and discharged. Six visits to Cedar Spine Clinic. No other care.",
        "documents": [doc("Mercy Ridge Hospital", "records"), doc("Mercy Ridge Hospital", "bill", 3980),
                      doc("Cedar Spine Clinic", "records"), doc("Cedar Spine Clinic", "bill", 2100)],
        "requests": [],
    },
}

PROVIDERS = [("Mercy Ridge Hospital", 6000), ("Cedar Spine Clinic", 2400), ("Harbor Point Imaging", 1900),
             ("Bayside Ambulance", 1700), ("Summit Physical Therapy", 2800), ("Union Street Pharmacy", 350),
             ("Northgate Urgent Care", 700), ("Lakeside Orthopedics", 3200)]
PHRASES = ["Seen at {}.", "Visits to {} are ongoing.", "Client mentions {} for follow-up.", "Went to {} last month."]
# Ways people refer to a provider that the name rules cannot resolve.
NICKNAMES = {"Cedar Spine Clinic": "the chiropractor on Fifth", "Northgate Urgent Care": "the walk-in place by work",
             "Harbor Point Imaging": "the MRI place"}


def closed_files(count: int = 40) -> list[dict]:
    """Each file is as it stood when the demand went out. `left_out` is what turned up afterwards."""
    rng = random.Random(11)
    files = []
    for n in range(count):
        visited = rng.sample(PROVIDERS, rng.randint(2, 5))
        late = [p for p in visited[1:] if rng.random() < .22]
        sentences, documents = [], []
        for name, cost in visited:
            said = NICKNAMES[name] if name in NICKNAMES and rng.random() < .3 else name
            sentences.append(rng.choice(PHRASES).format(said))
            if (name, cost) not in late:
                documents += [doc(name, "records"), doc(name, "bill", round(cost * rng.uniform(.6, 1.4)))]
        if rng.random() < .2:
            other = rng.choice([p for p in PROVIDERS if p not in visited])[0]
            sentences.append(rng.choice(["Was referred to {} but never went.",
                                         "Cancelled the {} appointment."]).format(other))
        files.append({"id": f"C-{n + 101}", "note": " ".join(sentences), "documents": documents, "requests": [],
                      "left_out": {name: round(cost * rng.uniform(.6, 1.4)) for name, cost in late}})
    return files
