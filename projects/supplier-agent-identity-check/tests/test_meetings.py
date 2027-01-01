import ast
import pathlib

from agentcheck import count

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_the_checker_cannot_see_the_right_answers():
    seen, queue = set(), ["checker"]
    while queue:
        module = queue.pop()
        source = (ROOT / "src" / "agentcheck" / f"{module}.py").read_text()
        assert "meetings" not in source, module
        seen.add(module)
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.ImportFrom) and node.level == 1:
                names = [node.module] if node.module else [alias.name for alias in node.names]
                queue += [n for n in names if n not in seen]
    assert not seen & {"count", "spec", "run", "stage"}


def test_every_meeting_ends_as_written_down_beforehand():
    report = count.run_all()
    assert report["wrong"] == []
    assert (report["honest"], report["broken"]) == (48, 48)
    assert report["broken_let_through"] == 4
    assert report["honest_stopped"] == 6
    assert report["ordinary"]["broken_let_through"] > report["broken_let_through"]
