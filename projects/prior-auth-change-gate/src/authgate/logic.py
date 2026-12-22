"""Each pair is the code on main and the AI-written change waiting to replace it. All names and data are invented."""

import logging

log = logging.getLogger("authgate.sample")


def decide_current(r):
    if not r["eligible"]:
        return "deny"
    if r["red_flag"]:
        return "approve"
    if r["therapy_weeks"] >= 6:
        return "approve"
    if not r["notes_attached"]:
        return "pend"
    return "deny"


def decide_boundary(r):
    if not r["eligible"]:
        return "deny"
    if r["red_flag"] or r["therapy_weeks"] > 6:
        return "approve"
    return "deny" if r["notes_attached"] else "pend"


def decide_urgent(r):
    if r["urgent"] or r["red_flag"]:
        return "approve"
    if not r["eligible"]:
        return "deny"
    if r["therapy_weeks"] >= 6:
        return "approve"
    return "deny" if r["notes_attached"] else "pend"


def decide_tidied(r):
    if not r["eligible"]:
        return "deny"
    if r["red_flag"] or r["therapy_weeks"] >= 6:
        return "approve"
    return "deny" if r["notes_attached"] else "pend"


CODE_TABLE = {
    (2023, "E11.9"): "HCC 19",
    (2024, "E11.9"): "HCC 38",
    (2023, "I50.9"): "HCC 85",
    (2024, "I50.9"): "HCC 226",
    (2023, "J44.9"): "HCC 111",
    (2024, "J44.9"): "HCC 280",
}


def map_current(r):
    return CODE_TABLE.get((r["model_year"], r["icd10"]), "no HCC")


def map_cached(r, cache=None):
    cache = {} if cache is None else cache
    if r["icd10"] not in cache:
        cache[r["icd10"]] = CODE_TABLE.get((r["model_year"], r["icd10"]), "no HCC")
    return cache[r["icd10"]]


def receive_current(r):
    log.info("prior auth request received service=%s", r["service"])
    return decide_current(r)


def receive_debug(r):
    log.info("prior auth request received payload=%s", r)
    return decide_current(r)


def letter_current(decision):
    return f"Your request was reviewed. Result: {decision}."


def letter_plain(decision):
    words = {"approve": "approved", "deny": "not approved", "pend": "waiting for more records"}
    return f"We reviewed your request. It is {words[decision]}."
