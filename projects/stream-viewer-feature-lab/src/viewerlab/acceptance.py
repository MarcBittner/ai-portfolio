from __future__ import annotations

from collections.abc import Callable

from .chat import ChatRoom, Rejected

Result = tuple[bool, str]


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def sent_message_reaches_the_feed() -> Result:
    clock = Clock()
    room = ChatRoom(clock)
    before = room.since(0)[-1]["id"]
    sent = room.send("abcd1234", "hello from the test")
    got = room.since(before)
    ok = any(m["id"] == sent["id"] and m["text"] == "hello from the test" for m in got)
    return ok, f"sent message {sent['id']} came back in the next poll after {before}" if ok else "sent message missing from the next poll"


def reconnect_catches_up_without_duplicates() -> Result:
    clock = Clock()
    room = ChatRoom(clock)
    last = room.since(0)[-1]["id"]
    clock.now += 11
    missed = room.since(last)
    ids = [m["id"] for m in missed]
    ok = bool(ids) and ids == list(range(last + 1, last + 1 + len(ids)))
    return ok, f"after 11 s offline the poll returned ids {ids[0]}..{ids[-1]} once each" if ok else f"gap or duplicate in {ids}"


def spam_is_slowed_with_a_wait_time() -> Result:
    clock = Clock()
    room = ChatRoom(clock)
    room.send("abcd1234", "first")
    try:
        room.send("abcd1234", "second")
    except Rejected as e:
        clock.now += 2
        room.send("abcd1234", "second")
        ok = e.status == 429 and e.retry_after == 2
        return ok, f"second message in the same second got HTTP {e.status}, retry in {e.retry_after} s, and was accepted after waiting"
    return False, "second message was not slowed"


def links_and_blocked_phrases_are_explained() -> Result:
    room = ChatRoom(Clock())
    codes = []
    for i, text in enumerate(["see http://example.org", "buy followers now", "x" * 201, "   "]):
        try:
            room.send(f"sid{i}0000", text)
        except Rejected as e:
            codes.append(e.code)
    ok = codes == ["link", "blocked", "too_long", "empty"]
    return ok, f"rejection codes {codes}" if ok else f"unexpected rejection codes {codes}"


CHECKS: dict[str, Callable[[], Result]] = {
    "C-CHAT-1": sent_message_reaches_the_feed,
    "C-CHAT-2": reconnect_catches_up_without_duplicates,
    "C-CHAT-3": spam_is_slowed_with_a_wait_time,
    "C-CHAT-4": links_and_blocked_phrases_are_explained,
}
