"""Hand-labelled expected results for the eval. Core modules never import this."""

REAL = {
    "d02": {"os", "patch"}, "d04": {"encryption"}, "d05": {"edr"}, "d07": {"os", "edr", "patch"},
    "d08": {"patch"}, "d09": {"checkin"}, "d15": {"encryption"}, "d16": {"managed"},
}
DECOYS = {("d12", "patch"), ("d12", "checkin"), ("d14", "edr")}

SIGNINS = [
    ("dana.reyes", "ledger-close", "allow"),
    ("omar.haddad", "ledger-close", "block"),
    ("omar.haddad", "wiki", "allow"),
    ("tom.becker", "source-code", "block"),
    ("tom.becker", "aws-prod-console", "block"),
    ("ravi.patel", "aws-prod-console", "step_up"),
    ("hana.kim", "payroll", "step_up"),
    ("hana.kim", "wiki", "allow"),
    ("mia.chen", "crm", "block"),
    ("max.roe", "wiki", "block"),
    ("eli.park", "source-code", "allow"),
    ("zoe.hart", "source-code", "block"),
    ("priya.nair", "aws-prod-console", "allow"),
    ("lena.fischer", "source-code", "block"),
    ("dana.reyes", "aws-prod-console", "block"),
]
