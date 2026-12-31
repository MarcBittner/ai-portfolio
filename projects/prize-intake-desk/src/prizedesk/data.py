"""A made-up competition. Every team, person, mentor and number here is invented."""

PRIZE = "Dry Ground Water Prize"

# (id, title, text, words an applicant's question would use)
RULES = [
    ("R1", "Who can enter", "A team has at least two people and a named lead. Individuals cannot enter alone.",
     "who enter team size people alone solo individual lead member"),
    ("R2", "Output target", "A system must produce at least 100 litres of drinking water per day.",
     "output target litres liters water day produce minimum much"),
    ("R3", "Energy limit", "A system must use no more than 2.0 kWh of energy for each litre of water.",
     "energy limit power kwh electricity consumption litre"),
    ("R4", "Field evidence", "The submission reports a field test of at least 30 days, with the number of days.",
     "field test evidence days long trial pilot proof"),
    ("R5", "Length", "The summary is between 60 and 400 words.",
     "length words long summary short maximum count"),
    ("R6", "Deadline", "First milestone deliverables close on 15 March 2027. Late files are not scored.",
     "deadline due date close late when submit milestone"),
    ("R7", "Intellectual property", "Teams keep the rights to their work. They agree to a public summary.",
     "rights intellectual property patent own ip publish keeps"),
]

CRITERIA = [
    ("evidence", "Field evidence", ("field", "tested", "measured", "logged", "days", "site", "sample", "lab")),
    ("cost", "Cost to run", ("cost", "price", "per litre", "parts", "maintenance", "repair", "filter", "$")),
    ("reach", "Who can use it", ("village", "household", "school", "clinic", "farmer", "community", "local", "operator")),
]

SUBMISSIONS = {
    "S-101": {"team": "Mistline", "lead": "Ines Halloway", "members": 4, "litres": 140, "kwh": 1.4, "days": 45,
              "topics": ["sorbents", "solar", "field testing"],
              "summary": "Mistline pulls water from night air with a salt-gel sorbent that dries in the sun. "
              "We tested two units at a dry upland site for 45 days and logged output each morning. "
              "The median day gave 140 litres. Energy was measured at 1.4 kWh per litre, almost all of it solar heat. "
              "Parts cost $2,300 per unit and the filter is changed every three months. "
              "A local operator at the village school learned maintenance in two afternoons. "
              "Water samples passed a lab check for metals and bacteria."},
    "S-102": {"team": "Saltwell", "lead": "Tomas Vreeland", "members": 3, "litres": 210, "kwh": 3.1, "days": 60,
              "topics": ["desalination", "membranes", "manufacturing"],
              "summary": "Saltwell treats brackish well water with a low pressure membrane stack. "
              "In a 60 day trial at a farmer cooperative we measured 210 litres per day. "
              "Energy use was 3.1 kWh per litre with the present pump. A smaller pump is on order. "
              "The membrane price is the largest cost and we expect repair by swapping one cartridge. "
              "The community pays for spare parts through a shared fund, and two operators were trained on site."},
    "S-103": {"team": "Fogcatch", "lead": "Priya Ostrander", "members": 2, "litres": 120, "kwh": 0.1, "days": 0,
              "topics": ["fog harvesting", "materials", "community"],
              "summary": "Fogcatch is a folding mesh that collects coastal fog with no pump at all. "
              "Our model says one 40 square metre frame gives 120 litres on a foggy day. "
              "We have not yet run a season in the field. The mesh and poles cost little, a household can repair "
              "them with cord, and a village committee would look after the tank and the filter."},
}

# name, topics, teams open, organisations they are tied to
MENTORS = [
    ("Ruth Kalder", ["sorbents", "materials"], 1, []),
    ("Devan Mbeki", ["solar", "field testing", "community"], 2, []),
    ("Hanne Solberg", ["membranes", "desalination", "manufacturing"], 0, []),
    ("Carlos Ibarra", ["desalination", "field testing"], 2, ["Saltwell"]),
    ("Amara Quist", ["community", "fog harvesting", "manufacturing"], 1, []),
    ("Leon Ferrant", ["materials", "membranes"], 3, []),
]

# the judge using the desk, and a team they may not score
JUDGE = {"name": "Judge 4", "recused": {"S-102": "advised this team last year"}}
