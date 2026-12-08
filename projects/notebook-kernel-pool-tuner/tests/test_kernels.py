import time

import pytest

from kpool.kernels import Pool, PoolFull


@pytest.fixture
def pool():
    p = Pool(max_kernels=2, idle_ttl_s=1.5, mem_mb=256, cell_timeout_s=2, reap_every_s=0.2)
    yield p
    p.close()


def test_state_persists_between_cells(pool):
    assert pool.run("a", "x = 41")["fresh_kernel"]
    r = pool.run("a", "x + 1")
    assert r["out"].strip() == "42" and not r["fresh_kernel"]


def test_memory_limit(pool):
    r = pool.run("a", "b = bytearray(10**9)")
    assert r["status"] == "oom" and "256 MB" in r["err"]
    assert pool.run("a", "1 + 1")["status"] == "ok"


def test_timeout_kills_kernel_and_state(pool):
    pool.run("a", "x = 1")
    assert pool.run("a", "while True: pass")["status"] == "timeout"
    r = pool.run("a", "x")
    assert r["fresh_kernel"] and "NameError" in r["err"]


@pytest.mark.parametrize("code", ["import socket; socket.create_connection(('example.com', 80))",
                                  "import os; os.system('id')", "open('/etc/motd', 'w')"])
def test_policy_denials(pool, code):
    r = pool.run("a", code)
    assert r["status"] == "error" and "kernel policy" in r["err"]


def test_idle_reaper(pool):
    pool.run("a", "x = 1")
    time.sleep(2.6)
    assert pool.snapshot()["counts"]["reaped"] == 1
    assert "NameError" in pool.run("a", "x")["err"]


def test_pool_cap_and_isolation(pool):
    pool.run("a", "secret = 1")
    pool.run("b", "1")
    with pytest.raises(PoolFull):
        pool.run("c", "1")
    assert "NameError" in pool.run("b", "secret")["err"]
    assert pool.snapshot()["counts"]["rejected"] == 1
