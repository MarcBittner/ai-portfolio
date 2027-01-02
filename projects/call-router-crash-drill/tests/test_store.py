"""The traps, against the store the routers use."""

import sqlite3
import threading

import pytest

from crashdrill import store as S


class Clock:
    t = 0.0

    def __call__(self):
        return self.t


def build(tmp_path, interps, callers, **kw):
    clock = Clock()
    path = str(tmp_path / "s.db")
    S.create(path, [{"id": n, "langs": langs, "idle_since": idle, "off_at": None} for n, langs, idle in interps], **kw)
    st = S.Store(path, clock)
    for cid, lang, arrive in callers:
        clock.t = arrive
        st.arrive(cid, lang, arrive)
    return st, clock


def test_two_routers_reach_for_one_caller(tmp_path):
    st, _ = build(tmp_path, [(1, ["Spanish"], 0), (2, ["Spanish"], 0)], [(1, "Spanish", 1)])
    got = []

    def go(name):
        other = S.Store(st.path, lambda: 2.0)
        got.append(other.claim(name))

    threads = [threading.Thread(target=go, args=(f"router{n}",)) for n in range(1, 9)]
    [t.start() for t in threads]
    [t.join(timeout=10) for t in threads]
    assert len([g for g in got if g]) == 1


def test_one_interpreter_two_languages_the_longer_wait_wins(tmp_path):
    st, clock = build(tmp_path, [(1, ["Spanish", "Portuguese"], 0)], [(5, "Portuguese", 1), (3, "Spanish", 2)])
    clock.t = 3
    assert st.claim("router1").caller == 5


def test_a_rare_language_does_not_wait_behind_forty_spanish_callers(tmp_path):
    callers = [(n, "Spanish", n / 100) for n in range(1, 41)] + [(41, "Haitian Creole", 5)]
    st, clock = build(tmp_path, [(1, ["French", "Haitian Creole"], 0)], callers)
    clock.t = 6
    assert st.claim("router1").caller == 41


def test_the_longest_idle_interpreter_gets_the_call(tmp_path):
    st, clock = build(tmp_path, [(1, ["Spanish"], -5), (2, ["Spanish"], -50)], [(1, "Spanish", 1)])
    clock.t = 2
    assert st.claim("router1").interp == 2


def test_a_dead_routers_caller_keeps_the_place_in_line(tmp_path):
    st, clock = build(tmp_path, [(1, ["Spanish"], 0)], [(1, "Spanish", 1), (2, "Spanish", 2)])
    clock.t = 3
    assert st.claim("router2").caller == 1  # and router 2 dies here
    clock.t = 3 + S.LEASE - 0.01
    assert st.expire("router1") == 0
    clock.t = 3 + S.LEASE  # the second in which the lease ends
    assert st.expire("router1") == 1
    again = st.claim("router3")
    assert (again.caller, again.attempt) == (1, 2)


def test_a_late_ring_is_refused_by_the_number_not_by_the_clock(tmp_path):
    st, clock = build(tmp_path, [(1, ["Spanish"], 0), (2, ["Spanish"], 1)], [(1, "Spanish", 1)])
    clock.t = 2
    old = st.claim("router2")
    assert clock.t < old.lease_end  # router 2 looks at the clock, then is stopped
    clock.t = 20
    st.expire("router1")
    new = st.claim("router1")
    assert st.ring("router2", old) is False
    assert st.ring("router1", new) is True
    refused = [e for e in st.events() if e["kind"] == "refused"]
    assert "try 2 is newer" in refused[0]["note"]


def test_a_late_connect_is_refused_and_the_accept_still_counts(tmp_path):
    st, clock = build(tmp_path, [(1, ["Spanish"], 0)], [(1, "Spanish", 1)])
    clock.t = 2
    old = st.claim("router2")
    st.ring("router2", old)
    clock.t = 5
    assert st.accept(old.offer, old.attempt)  # router 2 is dead by now: the accept goes to the store
    assert st.take_over("router1") is None  # its time has not run out
    clock.t = 2 + S.LEASE
    assert st.expire("router1") == 0  # an accepted call is never thrown back into the line
    new = st.take_over("router1")
    assert st.connect("router2", old) is False
    assert st.connect("router1", new) is True


def test_the_database_forbids_two_phones(tmp_path):
    st, clock = build(tmp_path, [(1, ["Spanish"], 0), (2, ["Spanish"], 1)], [(1, "Spanish", 1), (2, "Spanish", 1)])
    clock.t = 2
    first = st.claim("router1")
    other = 3 - first.caller
    for caller, interp in ((first.caller, 2), (other, first.interp)):
        with pytest.raises(sqlite3.IntegrityError):
            st.db.execute("INSERT INTO offer(caller,interp,router,attempt,state,lease_end,made_at) "
                          "VALUES(?,?,?,?,?,?,?)", (caller, interp, "x", 9, "claimed", 9, 9))


def test_hang_up_while_the_offer_is_open_frees_the_interpreter_at_once(tmp_path):
    st, clock = build(tmp_path, [(1, ["Spanish"], 0)], [(1, "Spanish", 1), (2, "Spanish", 2)])
    clock.t = 3
    c = st.claim("router1")
    st.ring("router1", c)
    st.hang_up(1)
    assert st.accept(c.offer, c.attempt) is False  # both in the same moment: the hang-up was first
    assert st.close_hang_ups("router3") == 1
    assert st.claim("router3").caller == 2


def test_a_declined_call_goes_to_someone_else(tmp_path):
    st, clock = build(tmp_path, [(1, ["Spanish"], 0), (2, ["Spanish"], 1)], [(1, "Spanish", 1)])
    clock.t = 2
    c = st.claim("router1")
    st.ring("router1", c)
    st.decline(c.offer, c.attempt)
    assert st.claim("router1").interp == 2
    assert st.claim("router1") is None


def test_an_interpreter_logs_off_with_an_offer_open(tmp_path):
    st, clock = build(tmp_path, [(1, ["Spanish"], 0), (2, ["Spanish"], 1)], [(1, "Spanish", 1)])
    clock.t = 2
    c = st.claim("router1")
    st.ring("router1", c)
    st.log_off(c.interp)
    again = st.claim("router1")
    assert (again.caller, again.interp) == (1, 2)


def test_nobody_on_duty_speaks_the_language(tmp_path):
    st, clock = build(tmp_path, [(1, ["Spanish"], 0)], [(1, "Somali", 1)])
    clock.t = 100
    assert st.claim("router1") is None
    assert st.state_of(1) == "waiting"
