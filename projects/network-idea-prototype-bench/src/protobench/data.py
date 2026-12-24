"""Invented region: two cloud on-ramps, four hubs and eighteen customer circuits."""

ON_RAMPS = ("on-ramp-north", "on-ramp-south")

# (end, end, kilometres, conduit). Two fibres in one conduit are cut by the same digger.
TRUNKS = [
    ("on-ramp-north", "hub-a", 40, "C-01"),
    ("hub-a", "hub-b", 90, "C-02"),
    ("hub-b", "on-ramp-south", 60, "C-03"),
    ("hub-a", "hub-c", 120, "C-04"),
    ("hub-c", "hub-d", 110, "C-05"),
    ("hub-d", "on-ramp-south", 150, "C-06"),
    ("hub-b", "hub-d", 130, "C-07"),
]

# (id, customer, segment, link Gbps, peak use percent, encrypted, [(hub, km, conduit)])
CIRCUITS = [
    ("CKT-101", "Harbor Freight Analytics", "enterprise", 100, 35, True, [("hub-a", 12, "L-101a"), ("hub-b", 85, "L-101b")]),
    ("CKT-102", "Juniper Imaging Labs", "enterprise", 10, 40, True, [("hub-a", 8, "L-102a")]),
    ("CKT-103", "Copperline Robotics", "enterprise", 10, 80, False, [("hub-b", 15, "L-103a"), ("hub-a", 95, "L-103b")]),
    ("CKT-104", "Bluestem Seed Genetics", "enterprise", 1, 40, True, [("hub-c", 30, "L-104a")]),
    ("CKT-105", "Northgate Render Studio", "enterprise", 40, 55, True, [("hub-b", 5, "L-105a"), ("hub-d", 135, "L-105b")]),
    ("CKT-106", "Ironwood Logistics", "enterprise", 10, 20, True, [("hub-d", 22, "L-106a"), ("hub-b", 150, "L-106b")]),
    ("CKT-107", "Saltmarsh Trading", "enterprise", 2, 30, False, [("hub-a", 6, "L-107a")]),
    ("CKT-201", "County Emergency Dispatch", "government", 10, 30, True, [("hub-a", 18, "L-201"), ("hub-b", 100, "L-201")]),
    ("CKT-202", "State Records Archive", "government", 40, 25, True, [("hub-b", 10, "L-202a"), ("hub-a", 92, "L-202b")]),
    ("CKT-203", "Regional Courts Network", "government", 2, 60, False, [("hub-c", 14, "L-203a")]),
    ("CKT-204", "Water District Control", "government", 1, 20, True, [("hub-d", 45, "L-204a"), ("hub-c", 130, "L-204b")]),
    ("CKT-205", "Transportation Operations", "government", 10, 50, False, [("hub-d", 9, "L-205"), ("hub-b", 138, "L-205")]),
    ("CKT-206", "Public Health Lab", "government", 10, 45, True, [("hub-a", 25, "L-206a"), ("hub-c", 125, "L-206b")]),
    ("CKT-301", "Prairie School Consortium", "community", 2, 70, True, [("hub-c", 310, "L-301a")]),
    ("CKT-302", "Lakeside Library System", "community", 1, 55, False, [("hub-a", 20, "L-302a")]),
    ("CKT-303", "Mesa Clinic Cooperative", "community", 10, 30, True, [("hub-d", 420, "L-303a"), ("hub-c", 480, "L-303b")]),
    ("CKT-304", "Valley Growers Exchange", "community", 1, 35, True, [("hub-d", 260, "L-304a")]),
    ("CKT-305", "Riverbend Town Hall", "community", 2, 25, True, [("hub-b", 35, "L-305a"), ("hub-a", 110, "L-305b")]),
]
