"""The figures the README quotes are the figures of the run."""
from pathlib import Path

from whoknows import count

README = (Path(__file__).parents[1] / "README.md").read_text()


def test_readme_table_matches_the_run():
    r = count.run()
    u, h = r["usual"], r["history"]
    for label, key in [("Still known and found", "found"), ("Still known and missed", "missed"),
                       ("Still known, answered cannot tell", "cannot_known"),
                       ("Called open without reason", "false_open"), ("Cannot tell, all cases", "cannot")]:
        assert f"| {label} | {u[key]} | {h[key]} |" in README
    assert f"calls {h['false_open']} cases open" in README
    written_on = count.evaluate(count.make_world(count.RULE_SEED))
    assert f"were written on, {written_on['history']['missed']} are" in README
