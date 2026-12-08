from control_plane import agent


def test_extracts_fenced_code():
    assert agent.extract_code("here:\n```python\nimport os\nprint(os.getcwd())\n```\nthanks") == "import os\nprint(os.getcwd())\n"


def test_rejects_prose_and_broken_code():
    assert agent.extract_code("I would use a parameterised query.") is None
    assert agent.extract_code("```python\ndef (:\n```") is None


def test_offline_samples_are_scanned_as_insecure():
    from control_plane.plane import Run
    for i in range(len(agent.TASKS)):
        run = Run()
        e = run.apply({"id": "l01", "tool": "fs_write", "args": {"path": "app/live.py", "content": agent.TASKS[i]["fallback"]}})
        assert e["decision"] == "fix" and e["findings"]
