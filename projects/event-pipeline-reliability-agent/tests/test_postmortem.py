import re

from pipewatch import agent, postmortem


def test_every_line_cites_a_cell_that_exists():
    inv = agent.investigate("backfill-replay", 0)
    text = postmortem.draft(inv)
    ids = {c["id"] for c in inv["cells"]}
    cited = set(re.findall(r"\[(c\d+)\]", text))
    assert cited and cited <= ids
    assert "dag-backfill-sessions" in text


def test_false_alarm_postmortem_proposes_no_change():
    text = postmortem.draft(agent.investigate("false-alarm", 0))
    assert "No change was proposed" in text
