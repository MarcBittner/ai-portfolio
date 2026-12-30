"""One invented bottling and packing line."""

MACHINES = {
    "filler": "Bottle filler",
    "capper": "Rotary capper",
    "labeler": "Labeler",
    "packer": "Case packer",
}

_COLS = ("id", "date", "machine", "symptom", "cause", "fix", "check", "safety", "who")
_ROWS = [
    ("N-101", "2026-03-04", "capper", "Caps going on crooked and cross threaded", "Starwheel timing drifted after a changeover", "Re-time the starwheel to the capping heads with the setup pin", "Run 50 bottles, none tilted", "Lock out before reaching into the starwheel", "Tech A"),
    ("N-102", "2026-06-19", "capper", "Loose caps failing the torque check", "Clutch pads on one head worn smooth", "Replace the clutch pads on that head and reset torque", "Torque tester reads in range on all heads", "Lock out and bleed air before opening a head", "Tech A"),
    ("N-103", "2026-09-02", "capper", "Caps jamming in the chute", "Static and dust on the chute rails in dry weather", "Wipe the rails and turn on the ionising bar", "Ten minutes of running with no jam", "Stop the sorter before clearing by hand", "Tech B"),
    ("N-104", "2026-02-11", "filler", "Bottles underfilled on two valves", "Valve seals swollen after the caustic wash", "Swap the seals on the two valves and rinse cold", "Checkweigher passes 20 bottles from each valve", "Depressurise the bowl first", "Tech C"),
    ("N-105", "2026-07-23", "filler", "Foaming over at the nozzle", "Product arriving too warm from the tank", "Check the chiller setpoint and slow the fill until product is cold", "No foam on the neck at full speed", "Wear eye protection near the bowl", "Tech C"),
    ("N-106", "2026-10-08", "filler", "Filler stops with low level alarm while tank is full", "Level probe coated with residue", "Clean the level probe and run a rinse", "Alarm stays clear for a full tank", "Close the supply valve before pulling the probe", "Tech A"),
    ("N-107", "2026-04-15", "labeler", "Labels wrinkled or lifting at the edge", "Condensation on cold bottles", "Turn up the air knife and check the dryer nozzles", "Labels flat after ten minutes in the cooler", "Keep hands clear of the applicator drum", "Tech B"),
    ("N-108", "2026-08-30", "labeler", "Label position creeping down the bottle", "Web tension roller bearing seized", "Replace the roller bearing and reset tension", "Position holds over a full reel", "Lock out before touching rollers", "Tech D"),
    ("N-109", "2026-05-27", "packer", "Cases crushed at the flap closer", "Guide rail set for the old case size", "Move the guide rails to the case size mark and save the recipe", "Twenty cases close square", "Lock out, the closer is pneumatic", "Tech D"),
    ("N-110", "2026-11-12", "packer", "Robot faults on missed pick, vacuum low", "Cracked suction cup and clogged vacuum filter", "Change the cups and the inline filter", "Vacuum gauge holds during a dry cycle", "Enter the cell only with the gate key", "Tech B"),
]
NOTES = [dict(zip(_COLS, r, strict=True)) for r in _ROWS]

CSV = """WO Number,Asset Name,Problem Description,Work Performed,Technician,Closed Date
7001,Rotary Capper 1,Crooked caps again,Re-timed starwheel,Tech A,2026-11-02
7002,Capper,Torque low on head 3,Changed clutch pads,Tech A,2026-11-20
7003,Filler,Underfill valve 4,Replaced seal,Tech C,2026-11-21
7004,Labeler,Wrinkled labels,,Tech B,2026-11-25
7005,Boiler Room Pump,Seal leak,Replaced seal,Tech C,2026-12-01
7006,Case Packer,Missed picks,New suction cups,Tech D,2026-12-04
7007,Filler,Foaming at nozzle,Lowered fill speed,Tech B,2026-12-09
"""
