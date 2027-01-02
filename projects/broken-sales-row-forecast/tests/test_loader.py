from breadrows import loader, maker


def test_every_broken_line_is_held_and_nothing_else():
    import json

    for name in ("page", "check1", "check2"):
        book = loader.load(maker.DATA / name)
        truth = json.loads((maker.DATA / name / "truth.json").read_text())
        want = {(shop, day, x["line"]) for shop, e in truth.items()
                for day, lines in e["broken"].items() for x in lines}
        assert {(r["shop"], r["day"], r["line"]) for r in book.held()} == want


def test_the_rules_never_read_the_right_answers():
    import inspect

    from breadrows import features, proof

    for module in (loader, proof, features):
        assert "truth" not in inspect.getsource(module)
