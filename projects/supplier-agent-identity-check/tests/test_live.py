import pathlib
import time

from agentcheck.run import run
from agentcheck.spec import Spec
from agentcheck.world import Keeper

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_started_30_days_ago_the_honest_order_still_passes():
    keeper = Keeper(now=time.time() - 30 * 86400)
    first = keeper.world
    assert run(keeper.current(), Spec()).verdict == "sent"
    assert keeper.world is not first


def test_old_and_new_records_stand_side_by_side_after_a_change():
    keeper = Keeper(now=time.time() - 13 * 3600)
    old = keeper.world.leaf("genuine")
    world = keeper.current()
    assert world.previous is not None
    assert world.previous.leaf("genuine").cert_pem == old.cert_pem
    assert run(world, Spec()).verdict == "sent"


def test_no_private_key_in_the_project():
    marker = "PRIVATE " + "KEY-----"
    for path in ROOT.rglob("*"):
        if path.is_file() and ".venv" not in path.parts and "__pycache__" not in path.parts:
            assert marker not in path.read_text(errors="ignore"), path
