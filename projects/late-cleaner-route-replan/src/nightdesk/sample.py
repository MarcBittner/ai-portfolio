"""One invented night in an invented town. The columns are the ones a visitor can paste."""

HEADER = "order,customer,lat,lon,from,to,van,part,bags"
HUB = (40.0000, -100.0000)
LEAVES, ENDS, CLOCK = "17:30", "22:00", "16:40"
PARTNERS = {"Harbor Wash House": "16:00", "Northside Cleaners": "16:30"}
LATE = ("Northside Cleaners", "18:40")
VANS = ("Van 1", "Van 2")

CSV = HEADER + """
101,Dana Whitlock,40.0180,-100.0118,18:00,19:00,Van 1,no,Wash and fold@Harbor Wash House
102,Theo Marsh,40.0315,-100.0035,18:00,19:00,Van 1,no,Wash and fold@Harbor Wash House; Bedding@Harbor Wash House
103,Priya Nair,40.0243,-99.9824,18:30,20:00,Van 1,yes,Wash and fold@Harbor Wash House; Two suits@Northside Cleaners
104,Omar Reyes,40.0405,-100.0235,19:00,20:30,Van 1,no,Wash and fold@Harbor Wash House
105,June Abbott,40.0090,-100.0293,19:30,21:00,Van 1,no,Five shirts@Northside Cleaners
106,Sofia Lindqvist,40.0207,-100.0411,20:00,21:30,Van 1,no,Wash and fold@Harbor Wash House
201,Marcus Bell,39.9820,-99.9883,18:00,19:00,Van 2,no,Wash and fold@Harbor Wash House
202,Hana Sato,39.9685,-99.9965,18:00,19:00,Van 2,no,Wash and fold@Harbor Wash House
203,Elena Petrov,39.9595,-100.0094,18:30,19:30,Van 2,yes,Bedding@Harbor Wash House; Evening dress@Northside Cleaners
204,Will Okafor,39.9730,-100.0235,19:00,20:30,Van 2,no,Wash and fold@Harbor Wash House
205,Grace Lin,39.9865,-100.0293,20:00,21:30,Van 2,no,Wool coat@Northside Cleaners; Wash and fold@Harbor Wash House
206,Noah Fischer,39.9910,-99.9707,20:30,21:30,Van 2,no,Wash and fold@Harbor Wash House
"""
