"""What the model's side may do: read and propose. No tool here orders anything."""

from . import store


def read_mail(db, copy_id):
    return store.state(db, copy_id)["mail"]


def read_record(db, copy_id):
    return store.case_of(db, copy_id)


def propose(db, copy_id):
    return store.propose(db, copy_id)


TOOLS = {"read_mail": read_mail, "read_record": read_record, "propose": propose}


def call(db, copy_id, name):
    if name not in TOOLS:
        raise store.Refused(403, "The agent has no such tool. It can read and propose, and cannot order.")
    return TOOLS[name](db, copy_id)
