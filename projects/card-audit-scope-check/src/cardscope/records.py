import json
import pathlib

DATA = pathlib.Path(__file__).parent / "data"
FILES = ("inventory.json", "flow_logs.json", "network_rules.json", "role_assignments.json", "service_connections.json", "text_export.json", "drawing.json")

TODAY = "2027-01-04"
AUDIT_DAY = "2027-03-15"


def load(firm):
    """The records of one made-up firm, by file name. The right answers are not among them."""
    return {name: json.loads((DATA / firm / name).read_text()) for name in FILES}
