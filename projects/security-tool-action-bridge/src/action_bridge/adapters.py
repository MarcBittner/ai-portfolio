"""Common function model: one verb, and for each console the request, the read-back and what counts as proof."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class Request:
    method: str
    path: str
    body: dict | None = None


@dataclass(frozen=True)
class Verb:
    send: Callable[[str, str], Request]  # (console record id, our reference)
    landed: Callable[[str, str], Request]
    did_land: Callable[[dict], bool]
    prove: Callable[[str], Request]
    in_force: Callable[[dict], bool]
    says_ok: str
    proof: str


def _harrier(action: str, state: str) -> Verb:
    return Verb(
        send=lambda rid, ref: Request("POST", f"/v2/devices/{action}", {"ids": [rid], "reference": ref}),
        landed=lambda rid, ref: Request("GET", f"/v2/jobs?reference={ref}"),
        did_land=lambda body: bool(body["jobs"]),
        prove=lambda rid: Request("GET", f"/v2/devices/{rid}"),
        in_force=lambda body: body["containment"] == state,
        says_ok="202 and a job number",
        proof=f'containment is "{state}"',
    )


def _otter(mode: str) -> Verb:
    return Verb(
        send=lambda rid, ref: Request("PUT", f"/agents/{rid}/network", {"mode": mode}),
        landed=lambda rid, ref: Request("GET", f"/agents/{rid}/network"),
        did_land=lambda body: body["desired"] == mode,
        prove=lambda rid: Request("GET", f"/agents/{rid}/network"),
        in_force=lambda body: body["effective"] == mode,
        says_ok="200 at once, before the host has checked in",
        proof=f'effective is "{mode}"',
    )


ADAPTERS: dict[str, dict[str, Verb]] = {
    "harrier": {"isolate_host": _harrier("contain", "contained"), "release_host": _harrier("lift", "normal")},
    "otter": {"isolate_host": _otter("quarantine"), "release_host": _otter("open")},
}

# What a console offers that looks close but does not do the job.
NEAR_MISS = {"cobalt": "Cobalt MDM can lock the screen, but a locked host is still on the network"}


def function_map() -> list[dict]:
    rows = []
    for source, verbs in ADAPTERS.items():
        for name, verb in verbs.items():
            req = verb.send("{id}", "{reference}")
            rows.append(
                {
                    "verb": name,
                    "source": source,
                    "request": f"{req.method} {req.path}",
                    "body": req.body,
                    "says_ok": verb.says_ok,
                    "proof": verb.proof,
                }
            )
    return rows
