"""Change plan for the replay, built from the dry run so every number in it is computed."""

from __future__ import annotations

from . import day, pipeline


def build(mapping: dict) -> dict:
    s = pipeline.hardened(day.events())
    dead = len(s.dead)
    before = pipeline.scorecard(s, day.events())
    pipeline.replay(s, mapping)
    after = pipeline.scorecard(s, day.events())
    money = (before["dollars_off_cents"] - after["dollars_off_cents"]) / 100
    return {
        "business": (f"{dead} patient payments (${money:,.2f}) were collected by the processor but are missing from the practices' books. "
                     "Replaying them fixes the books without charging anyone again."),
        "validate": (f"Dry run: wrong balances go from {before['wrong_balances']} to {after['wrong_balances']}; "
                     f"dead letters from {dead} to {after['dead_letters']}."),
        "rollout": "Replay one office first, compare against the processor file, then the other two.",
        "rollback": "Each replayed posting is keyed by payment reference, so it can be reversed one for one. No card is charged by a replay.",
        "test": "Contract test for the v2 payload in the processor adapter, so the next shape change fails in CI instead of in the ledger.",
        "tradeoff": "Dead-lettering delays a posting (on-time SLO takes the hit). Guessing at the field would post wrong money, which costs more to undo.",
    }
