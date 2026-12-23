"""The standard plan every site follows, and the invented sample sites."""

STAGES = ["Site acquisition", "Design", "Permitting", "Construction", "Deployment", "Launch readiness"]

# key, stage, title, days, team, source (None = our own work, else the outside system that reports it)
TASKS = [
    ("lease", "Site acquisition", "Sign the site lease", 14, "Real Estate", None),
    ("survey", "Site acquisition", "Survey the site", 5, "Real Estate", None),
    ("design", "Design", "Approve the infrastructure design", 10, "Hardware", None),
    ("zoning", "Permitting", "Zoning permit", 30, "Real Estate", "Permit portal"),
    ("building", "Permitting", "Building permit", 21, "Construction", "Permit portal"),
    ("airspace", "Permitting", "Airspace authorization", 45, "Flight Operations", "Permit portal"),
    ("pad", "Construction", "Pour the pad and run power", 12, "Construction", None),
    ("inspection", "Construction", "Electrical inspection", 4, "Construction", "Permit portal"),
    ("equipment", "Deployment", "Dock equipment arrives from the factory", 35, "Manufacturing", "ERP"),
    ("install", "Deployment", "Install the dock and chargers", 6, "Manufacturing", None),
    ("flights", "Launch readiness", "Fly the test deliveries", 5, "Flight Operations", None),
    ("golive", "Launch readiness", "Launch go / no-go", 1, "Launch Operations", None),
]

DEPENDS = {
    "survey": ["lease"],
    "design": ["survey"],
    "zoning": ["design"],
    "building": ["design"],
    "airspace": ["survey"],
    "pad": ["zoning", "building"],
    "inspection": ["pad"],
    "equipment": ["design"],
    "install": ["inspection", "equipment"],
    "flights": ["install", "airspace"],
    "golive": ["flights"],
}

# code, name, market, target in days, tasks done, {task: days until the outside party says it will finish}, rejected
SITES = [
    ("PHX-01", "Mesa rooftop dock", "Phoenix", 45, ["lease", "survey", "design"],
     {"zoning": 20, "building": 10, "airspace": 30, "equipment": 28}, {}),
    ("AUS-02", "Round Rock hospital dock", "Austin", 30,
     ["lease", "survey", "design", "zoning", "building", "airspace"], {"equipment": 9}, {}),
    ("TUL-03", "Tulsa pharmacy lot", "Tulsa", 70, ["lease", "survey", "design"],
     {"building": 12, "airspace": 25, "equipment": 33},
     {"zoning": "City asked for a noise study before it will approve"}),
    ("CLT-04", "Charlotte fulfillment yard", "Charlotte", 130, ["lease"], {}, {}),
]
