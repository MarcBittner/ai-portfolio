from pathlib import Path

HERE = Path(__file__).parent
FILES = {
    "sheet": (HERE / "move.yaml").read_text(),
    "connections": (HERE / "connections.txt").read_text(),
    "webconfig": (HERE / "web.config").read_text(),
    "hosts": (HERE / "hosts.txt").read_text(),
    "tasks": (HERE / "tasks.csv").read_text(),
    "scripts": (HERE / "scripts.txt").read_text(),
    "plan": (HERE / "plan.json").read_text(),
}
