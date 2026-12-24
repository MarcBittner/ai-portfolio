from phipath.model import parse_design
from phipath.sample import sample_designs


def design(components: str, flows: str, clients: int = 1, stays: str = "us", hours: int = 10, name: str = "T"):
    return parse_design(f"name: {name}\nhours_returned_per_week: {hours}\nclients: {clients}\ndata_stays_in: [{stays}]\n"
                        f"components:\n{components}\nflows:\n{flows}\n")


def comp(id, kind, run_by="us", runs_in="us", **more):
    extra = "".join(f", {k}: {str(v).lower() if isinstance(v, bool) else v}" for k, v in more.items())
    return f"  - {{id: {id}, name: {id}, kind: {kind}, run_by: {run_by}, runs_in: [{runs_in}]{extra}}}"


def flow(a, b, fields, auth="workload", **more):
    extra = "".join(f", {k}: {str(v).lower() if isinstance(v, bool) else v}" for k, v in more.items())
    return f"  - {{from: {a}, to: {b}, fields: [{fields}], auth: {auth}{extra}}}"


def lines(*items):
    return "\n".join(items)


def sample(name):
    return next(parse_design(t) for t in sample_designs() if t.startswith(f"name: {name}"))
