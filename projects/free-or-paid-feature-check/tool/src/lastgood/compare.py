"""Put the parts' findings in one list."""

from lastgood.profile import part


def compare(old, new, rules=None):
    """Return a list of {"part", "text"}."""
    rules = rules or {}
    columns, kinds, counts, doubles, teamrules = map(part, ("columns", "kinds", "counts", "doubles", "teamrules"))
    if columns:
        pairs, said = columns.match(old, new)
        found = [("columns", None, t) for t in said]
    else:
        after = {c["name"]: c for c in new["columns"]}
        pairs, found = [(c, after[c["name"]]) for c in old["columns"] if c["name"] in after], []
    if kinds:
        found += [("kinds", c, t) for c, t in kinds.compare(pairs)]
    if counts:
        found += [("counts", c, t) for c, t in counts.compare(old, new, pairs)]
    if doubles:
        found += [("doubles", c, t) for c, t in doubles.compare(old, new)]
    ignored = set(rules.get("ignore", []))
    result = [{"part": p, "text": t} for p, column, t in found if column not in ignored]
    if teamrules:
        result += [{"part": "teamrules", "text": t} for t in teamrules.check(new, rules)]
    return result
