"""A small clock: take the next event off a heap, give each waiting job to a free person, oldest first."""

import heapq
from dataclasses import dataclass, field


@dataclass
class Stage:
    pool: str
    minutes: float
    holds_answer: bool = True  # False: done after the customer already has the reply


@dataclass
class Job:
    key: object
    arrival: float
    stages: list


@dataclass
class Done:
    started: dict = field(default_factory=dict)
    sent: dict = field(default_factory=dict)
    busy: float = 0.0


def simulate(jobs, people):
    """jobs: list of Job; people: how many work in each pool."""
    done, free = Done(), dict(people)
    waiting = {pool: [] for pool in people}
    events = [(job.arrival, n, n, -1) for n, job in enumerate(jobs)]  # (time, order, job, stage finished)
    heapq.heapify(events)
    serial = len(jobs)
    while events:
        now = events[0][0]
        while events and events[0][0] == now:
            _, _, n, finished = heapq.heappop(events)
            job = jobs[n]
            if finished >= 0:
                free[job.stages[finished].pool] += 1
            following = finished + 1
            if job.key not in done.sent and not any(s.holds_answer for s in job.stages[following:]):
                done.sent[job.key] = now
            if following < len(job.stages):
                heapq.heappush(waiting[job.stages[following].pool], (job.arrival, n, following))
        for pool, queue in waiting.items():
            while queue and free[pool]:
                _, n, s = heapq.heappop(queue)
                job = jobs[n]
                free[pool] -= 1
                done.started.setdefault(job.key, now)
                done.busy += job.stages[s].minutes
                heapq.heappush(events, (now + job.stages[s].minutes, serial, n, s))
                serial += 1
    return done
