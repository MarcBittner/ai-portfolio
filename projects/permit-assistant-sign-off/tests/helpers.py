from permitdesk import agent, planners, store


class Clock:
    def __init__(self):
        self.now = 1_000_000.0

    def __call__(self):
        return self.now


def visit(clock=None):
    return store.Visit(clock=clock or Clock())


def run(v, message_id, planner=None, **kw):
    r = agent.start(v, message_id)
    agent.loop(v, r, planner or planners.Rules(message_id), **kw)
    return r


def pending(v):
    return [a for a in v.actions if a["status"] == "waiting"]
