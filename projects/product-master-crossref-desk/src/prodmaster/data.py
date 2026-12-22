"""Invented supplier feeds. The last field is the true item, used only to score matching and classification."""

FEED_NAMES = {"mfr": "Manufacturer file", "pim": "Product information system",
              "acq": "Acquired distributor ERP", "branch": "Branch item setup"}

# feed, source SKU, manufacturer, part number, UPC, description, unit, true item
ROWS = [
    ("mfr", "BW-BV075F", "Brasswell", "BV-075-F", "612345000012", 'Ball valve 3/4 in brass FIP 600WOG full port', "EA", "A"),
    ("pim", "100482", "BRASSWELL MFG", "BV075F", "612345000012", 'Ball Valve, Brass, 3/4", Female Thread', "EA", "A"),
    ("acq", "AQ-7781", "Brasswell Mfg.", "BV075F", "", 'BV 3/4 BRS FIP 600WOG', "EACH", "A"),
    ("branch", "BR12-0031", "BRASSWELL", "075 BALL", "", '3/4 BRASS BALL VLV THREADED FIP', "EA", "A"),
    ("mfr", "BW-BV100F", "Brasswell", "BV-100-F", "612345000029", 'Ball valve 1 in brass FIP 600WOG full port', "EA", "B"),
    ("acq", "AQ-7782", "Brasswell Mfg.", "BV100F", "612345000012", 'BV 1 BRS FIP 600WOG', "EACH", "B"),
    ("mfr", "BW-BV075S", "Brasswell", "BV-075-S", "612345000036", 'Ball valve 3/4 in brass sweat 600WOG', "EA", "C"),
    ("pim", "100497", "BRASSWELL MFG", "BV075S", "612345000036", 'Ball Valve, Brass, 3/4", Solder End', "EA", "C"),
    ("mfr", "NP-PVC4040", "Northpipe", "4004-040", "712345000019", 'PVC pressure pipe 4 in SCH40 20 ft plain end', "FT", "D"),
    ("acq", "AQ-2210", "North Pipe Co", "4004040", "712345000019", 'PIPE PVC 4 SCH40 PE 20FT', "FT", "D"),
    ("branch", "BR07-0410", "NORTHPIPE", "4X20 S40", "", '4" PVC SCH40 PRESSURE PIPE 20FT JOINT', "FT", "D"),
    ("mfr", "AF-WH40G", "Aquaforge", "AF40-NG", "812345000016", 'Water heater 40 gal natural gas tank', "EA", "E"),
    ("pim", "200113", "Aqua Forge", "AF40NG", "812345000016", 'Residential Gas Water Heater, 40 Gallon', "EA", "E"),
    ("branch", "BR12-0788", "AQUAFORGE", "40G NAT", "", 'AQUAFORGE 40 GAL NAT GAS WTR HTR', "EA", "E"),
    ("mfr", "AF-WH50E", "Aquaforge", "AF50-EL", "812345000023", 'Water heater 50 gal electric tank', "EA", "F"),
    ("acq", "AQ-9014", "Aquaforge Inc", "AF50EL", "", 'WH ELEC 50 GAL', "EACH", "F"),
    ("mfr", "CH-90E075", "Copperline", "W-90-075", "912345000013", 'Copper 90 degree elbow 3/4 in sweat', "EA", "G"),
    ("acq", "AQ-3305", "Copper Line", "W90075", "912345000013", 'ELL 90 CU 3/4 CXC', "EACH", "G"),
    ("branch", "BR03-0119", "COPPERLINE", "90-34", "", '3/4 CU 90 ELBOW SWEAT', "EA", "G"),
    ("mfr", "HV-GV6MJ", "Hydrovane", "GV-600-MJ", "512345000015", 'Resilient wedge gate valve 6 in ductile iron MJ 250 PSI',
     "EA", "H"),
    ("pim", "300871", "HydroVane", "GV600MJ", "512345000015", 'Gate Valve, 6", Ductile Iron, Mechanical Joint', "EA", "H"),
    ("acq", "AQ-6620", "Hydro Vane", "GV600MJ", "", '6 RW GV DI MJ OL', "EACH", "H"),
    ("mfr", "CL-CC036", "Calder", "C36-A", "412345000018", 'Air conditioner condenser 3 ton 14 SEER2', "EA", "I"),
    ("branch", "BR21-0052", "CALDER HVAC", "C36A", "", 'CALDER 3 TON AC COND UNIT 14 SEER2', "EA", "I"),
    ("branch", "BR03-0204", "HYDROVANE", "GV400", "", "4 IN DI GV", "EA", "M"),
    ("acq", "AQ-4471", "Brasswell Mfg.", "PRV-075", "612345000043", 'PRV 3/4 BRS FIP 25-75 ADJ', "EACH", "J"),
    ("branch", "BR12-0932", "BRASSWELL", "PR075", "", '3/4 BRASS PRESS RED VLV FIP', "EA", "J"),
    ("acq", "AQ-5108", "Copper Line", "DIEL-075", "912345000044", 'DIEL UN 3/4 FIP X CXC', "EACH", "K"),
    ("acq", "AQ-8842", "Northpipe", "TW-0520", "712345000057", 'WHT TAPE 1/2 X 520 PTFE', "RL", "L"),
]
