"""The opening morning, made from a fixed seed, and the sender that plays it against the web."""

import heapq
import http.client
import json
import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from .names import BIG, NUMBERS, SCHOOLS

SEED = 2027
# Written down before the first run: under fair turns no other district's family waits longer.
FAIR_LIMIT_SECONDS = 2.0
QUIET_LEAD_SECONDS = 3.0
ORDINARY_EVERY_SECONDS = 2.0
ORDINARY_UNTIL_SECONDS = 14.0
RUSH_APPLICATIONS = 160
RUSH_OVER_SECONDS = 3.0
SENT_TWICE = 10
RUN_LIMIT_SECONDS = 60
PUPILS_BIG = 260
PUPILS_OTHER = 20

SUBMIT = """mutation($n: String!, $s: String!, $k: String!) {
  submitApplication(pupilNumber: $n, school: $s, clientKey: $k) { alreadyThere } }"""


def pupil_number(district, index):
    return district * 100_000 + index


def plan(seed=SEED):
    """Each entry is one family pressing send: when, which district, which pupil."""
    chance = random.Random(seed)
    sends = []
    used = {number: 0 for number in NUMBERS}

    def add(at, district):
        index = used[district]
        used[district] += 1
        sends.append({"at": round(at, 3), "district": district, "number": pupil_number(district, index),
                      "school": chance.choice(SCHOOLS), "key": f"{district}-{index}"})

    for district in NUMBERS:
        at = chance.uniform(0, ORDINARY_EVERY_SECONDS)
        until = QUIET_LEAD_SECONDS if district == BIG else ORDINARY_UNTIL_SECONDS
        while at < until:
            add(at, district)
            at += ORDINARY_EVERY_SECONDS
    rush = []
    for _ in range(RUSH_APPLICATIONS):
        add(QUIET_LEAD_SECONDS + chance.uniform(0, RUSH_OVER_SECONDS), BIG)
        rush.append(sends[-1])
    for first in chance.sample(rush, SENT_TWICE):
        sends.append(dict(first, at=round(first["at"] + 0.4, 3), again=True))
    return sorted(sends, key=lambda send: (send["at"], send["key"]))


def post(connection, key, query, variables=None):
    body = json.dumps({"query": query, "variables": variables or {}})
    connection.request("POST", "/graphql", body, {"Content-Type": "application/json",
                                                    "Authorization": "District " + key})
    response = connection.getresponse()
    return response.status, response.headers.get("Retry-After"), json.loads(response.read())


def play(sends, port, keys, started):
    """Send on time; on "busy" wait as long as asked and send the same application again."""
    log = {"first_sent": {}, "district_of": {}, "busy": {number: 0 for number in NUMBERS},
           "busy_sample": None, "sent_twice": 0, "failed": []}
    queue = [(send["at"], order, send) for order, send in enumerate(sends)]
    heapq.heapify(queue)
    order, open_sends = len(queue), len(queue)
    wake = threading.Condition()
    local = threading.local()

    def deliver(send):
        nonlocal order, open_sends
        retry = None
        try:
            if not hasattr(local, "connection"):
                local.connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            status, after, body = post(local.connection, keys[send["district"]], SUBMIT,
                                       {"n": str(send["number"]), "s": send["school"], "k": send["key"]})
            if status == 429:
                retry = float(after)
                with wake:
                    log["busy"][send["district"]] += 1
                    log["busy_sample"] = {"status": status, "retry_after": after,
                                          "message": body["errors"][0]["message"]}
            elif status != 200 or body.get("errors"):
                log["failed"].append(f"{status} {body.get('errors')}")
            elif body["data"]["submitApplication"]["alreadyThere"]:
                with wake:
                    log["sent_twice"] += 1
        except (OSError, http.client.HTTPException):
            del local.connection
            retry = 0.5
        with wake:
            if retry is None:
                open_sends -= 1
            else:
                order += 1
                heapq.heappush(queue, (time.time() - started + retry, order, send))
            wake.notify()

    # Each district's families send from their own devices: one district's rush must not hold up
    # another's send button, so the biggest has a sender of its own.
    with ThreadPoolExecutor(max_workers=6) as big, ThreadPoolExecutor(max_workers=4) as rest:
        while open_sends and time.time() - started < RUN_LIMIT_SECONDS:
            with wake:
                if not queue:
                    wake.wait(0.2)
                    continue
                delay = queue[0][0] - (time.time() - started)
                if delay > 0:
                    wake.wait(min(delay, 0.2))
                    continue
                send = heapq.heappop(queue)[2]
            log["first_sent"].setdefault(send["key"], time.time())
            log["district_of"][send["key"]] = send["district"]
            (big if send["district"] == BIG else rest).submit(deliver, send)
    return log
