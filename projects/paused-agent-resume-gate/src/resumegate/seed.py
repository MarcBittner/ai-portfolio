"""The sample: a run approved in the afternoon whose worker dies a minute later, found the next day at noon."""
import uuid

from . import engine, policy
from .store import Store

TENANT = "lakeside"
POLICY = ("Members may ask for a credit when an amenity is closed for 5 days or more. "
          "They receive 50 percent of daily dues for each closed day. No credit is larger than $75. "
          "Credits go out only after a manager approves them, and an approval is valid for 48 hours.")
MEMBERS = [
    ("LC-1042", "Family", 18600, "autopay", "active"), ("LC-1057", "Single", 12000, "autopay", "active"),
    ("LC-1063", "Family", 18600, "till", "active"), ("LC-1071", "Junior", 6000, "autopay", "active"),
    ("LC-1088", "Premier", 60000, "autopay", "active"), ("LC-1094", "Single", 12000, "autopay", "paused"),
    ("LC-1103", "Family", 18600, "till", "active"), ("LC-1116", "Family", 18600, "autopay", "active"),
]


def _die():
    raise engine.Killed


def fill(s: Store) -> None:
    with s.tx():
        s.set_meta("clock", "2026-05-14T16:10")
        s.set_meta("sample", uuid.uuid4().hex)
        for tenant, rows in ((TENANT, MEMBERS), ("harbor", [("HS-2207", "Single", 9900, "autopay", "active")])):
            s.j.executemany("INSERT INTO member(tenant,id,plan,dues_cents,pays,status) VALUES(?,?,?,?,?,?)",
                            [(tenant, *r) for r in rows])
        s.save_policy(TENANT, POLICY, policy.read(POLICY))
    run = engine.plan(s, TENANT, "Pool", "2026-05-05", "2026-05-13", [m[0] for m in MEMBERS])
    s.advance(55)
    engine.approve(s, run, [(a["id"], a["digest"]) for a in engine.view(s, run)["actions"] if a["kind"] == "credit"])
    s.advance(1)
    try:
        engine.work(s, run, kill=(2, 2), on_kill=_die)
    except engine.Killed:
        s.log(run, "Platform", "Worker lost in batch 2. Three calls had left, no receipt was saved")
    s.advance(16 * 60 + 14)
    s.save_member(TENANT, "LC-1071", desk_credit="Pool")
    s.save_member(TENANT, "LC-1088", dues_cents=54000)
    s.save_member(TENANT, "LC-1116", dues_cents=12000)
    s.advance(2 * 60 + 40)
    s.set_meta("ready", "1")
