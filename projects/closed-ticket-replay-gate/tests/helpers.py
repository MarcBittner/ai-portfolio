from replaygate.model import Answer, Condition, Map, Settings, Step
from replaygate.tickets import Dataset, Ticket


def ticket(n, did, message="I cannot sign in", day=1, minutes=10.0, **fields):
    return Ticket(id=f"T{n}", day=day, message=message, did=did, minutes=minutes, fields=fields)


def dataset(tickets):
    names = sorted({k for t in tickets for k in t.fields})
    return Dataset(tickets=tickets, fields=names, after_reply=[], skipped=0)


def one_step(answer="Reset link", when=None, sid="s1", **kw):
    return Step(id=sid, when=when or [], answer=answer, **kw)


def is_(field, value):
    return Condition(field=field, value=value)


def says(*words):
    return Condition(words=list(words))


ANSWERS = [Answer(name="Reset link", risk="information"), Answer(name="Login guide", risk="information"),
           Answer(name="Move account", risk="account"), Answer(name="Take offline", risk="restricted")]


def make_map(*steps):
    return Map(goal="", steps=list(steps))


SETTINGS = Settings(information_limit=5, account_limit=2, review_minutes=2, rework_minutes=20)
