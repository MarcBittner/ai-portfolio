"""Cases worked out by hand; the arithmetic is written beside each expectation."""
import json
import random
from pathlib import Path

import pytest

from rightsizing.planner import Desk
from rightsizing.schema import Gpu, LoadTest, Model, Review, Traffic
from rightsizing.sizing import size

M = Model(id="m", name="M", params_b=10, kv_bytes_per_token=100_000)
G = Gpu(id="g", memory_gb=24, nodes=1, rent_usd_hour=1)
T = LoadTest(model="m", precision="fp8", gpu="g", gpus=1, step_base_ms=20, step_per_seq_ms=0.5, prefill_tok_s=10_000)


def traffic(**kw):
    return Traffic(**{"peak_rps": 4, "prompt": 2000, "prompt_p95": 3500, "output": 500, **kw})


def run(t=None, gap=40, first=2000, spare=0, context=8000, cache=False):
    return size(M, G, T, t or traffic(), first, gap, spare, context, cache)


def test_replicas_by_hand():
    # memory: 24 x 0.9 - 10 x 1.0 = 11.6 GB; one request holds 4,000 tokens x 100 KB = 0.4 GB, so 29 fit
    # 26 running: step 33 ms, 0.2 s prompt + 500 x 0.033 / 26 = 0.8346 GPU-s, 0.70 / 0.8346 = 0.8387 rps
    # prompt share 0.8387 x 0.2 = 0.1677, gap 33 / 0.8323 = 39.65 ms; 27 running gives 40.39 ms, over the limit
    s = run()
    # first word, 2,000 tokens read in 200 ms + 3.906 pieces x 33 ms = 329 ms, busy 0.8387 x 0.329 = 0.276
    #   prompts ahead 2.5 x 329 x 0.276 / 0.724 = 313; long prompt 350 + 6.836 x 33 = 576
    #   an answer takes 500 x 39.65 = 19.83 s, places 0.8387 x 19.83 / 26 = 0.6395 full, all taken 0.6395^6.348 = 0.0586
    #   free place 19,825 / 26 / 0.3605 x ln(0.0586 / 0.05) = 336; together 1,225 ms
    assert (s.fit_memory, s.running, s.limit) == (29, 26, "speed limits")
    assert s.rps == pytest.approx(0.8387, abs=1e-4)
    assert s.gap_ms == pytest.approx(39.65, abs=0.01)
    assert s.first_word_ms == pytest.approx(1225, abs=3)
    assert (s.replicas, s.gpus) == (5, 5)  # 4 / 0.8387 = 4.77


def test_a_looser_gap_makes_memory_the_limit_and_a_spare_adds_one_replica():
    s = run(gap=60, spare=1)
    assert (s.running, s.limit, s.replicas) == (29, "memory", 6)


def test_shorter_context_cuts_what_each_request_holds():
    # context 2,000 leaves 1,500 for the prompt: 2,000 tokens x 100 KB = 0.2 GB, so 58 fit
    assert run(gap=100, context=2000).fit_memory == 58


def test_shared_prefix_is_read_once():
    # 1,000 of 2,000 prompt tokens cached: 0.1 s to read instead of 0.2 s
    plain, cached = run(traffic(prefix=1000)), run(traffic(prefix=1000), cache=True)
    assert cached.rps > plain.rps and cached.first_word_ms < plain.first_word_ms
    assert cached.rps == pytest.approx(
        0.70 / (0.1 + 500 * (20 + 0.5 * cached.running) / 1000 / cached.running))


def test_setups_that_cannot_work_say_why():
    assert "does not fit" in run(traffic(prompt_p95=120_000), context=200_000).problem
    assert "between words" in run(gap=15).problem
    assert "first word" in run(first=300).problem
    assert "no room" in run(context=500).problem


def simulate(s, t, test, cache, seed, seconds):
    """Independent check: a step-by-step batching server with random arrivals and lengths, not the formula."""
    rng, now, arrivals, at = random.Random(seed), 0.0, [], 0.0
    prefix = t.prefix if cache else 0
    short = (t.prompt - 0.08 * t.prompt_p95) / 0.92  # 8% long prompts, and the typical length as the mean
    while at < seconds:
        at += rng.expovariate(s.rps)
        arrivals.append(at)
    waiting, active, first, gaps, i = [], [], [], [], 0
    while i < len(arrivals) or waiting or active:
        while i < len(arrivals) and arrivals[i] <= now:
            waiting.append([arrivals[i], max(1, (t.prompt_p95 if rng.random() < 0.08 else short) - prefix)])
            i += 1
        if not waiting and not active:
            now = arrivals[i]
            continue
        running = len(active)
        step = (test.step_base_ms + test.step_per_seq_ms * running) / 1000 if running else 0.0
        if waiting and running < s.running:
            chunk = min(512, waiting[0][1])
            waiting[0][1] -= chunk
            step += chunk / test.prefill_tok_s
        now += step
        for a in active:
            a[0] -= 1
            a[1] += step
        for a in [a for a in active if a[0] == 0]:
            active.remove(a)
            gaps.append(a[1] / a[2] * 1000)
        if waiting and waiting[0][1] <= 0:
            first.append((now - waiting.pop(0)[0]) * 1000)
            n = max(1, round(rng.gauss(t.output, t.output / 5)))
            active.append([n, 0.0, n])
    return sorted(first), sorted(gaps)


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_a_simulated_replica_at_the_planned_rate_keeps_its_promises(seed):
    s, t = run(), traffic()
    first, gaps = simulate(s, t, T, False, seed, 1500)
    assert len(first) > 1000
    assert first[int(len(first) * 0.95)] <= s.first_word_ms * 1.15
    assert sum(gaps) / len(gaps) <= 40
    assert gaps[int(len(gaps) * 0.95)] <= 40 * 1.05


def sample_desk():
    return Desk(Review(**json.loads((Path(__file__).parents[1] / "src/rightsizing/sample.json").read_text())))


def test_every_setup_in_the_sample_keeps_its_promises_in_simulation():
    desk, checked = sample_desk(), 0
    for p in desk.r.products:
        for a in desk.assessed[p.id]:
            if not a.size or a.size.problem:
                continue
            setup = p.setups[a.index]
            longest = min(p.traffic.prompt_p95, setup.context - p.traffic.output)
            t = p.traffic.model_copy(update={"prompt_p95": longest, "prompt": min(p.traffic.prompt, longest)})
            test = desk.tests[(setup.model, setup.precision, setup.gpu)]
            first, gaps = simulate(a.size, t, test, setup.cache, 7, 1200 / a.size.rps)
            assert first[int(len(first) * 0.95)] <= p.first_word_ms, a.label
            assert sum(gaps) / len(gaps) <= p.gap_ms, a.label
            checked += 1
    assert checked > 15


def test_nine_in_ten_random_products_keep_both_limits_in_simulation():
    """It is an estimate: the README says a load test still has the last word."""
    desk, rng, kept, checked = sample_desk(), random.Random(11), 0, 0
    while checked < 40:
        test, prompt = rng.choice(desk.r.load_tests), rng.randint(300, 6000)
        t = Traffic(peak_rps=5, prompt=prompt, prompt_p95=int(prompt * rng.uniform(1.1, 3)), output=rng.randint(60, 600))
        first_limit, gap_limit = rng.uniform(1500, 9000), rng.uniform(30, 80)
        s = size(desk.models[test.model], desk.gpus[test.gpu], test, t, first_limit, gap_limit, 0, 32_000, False)
        if s.problem:
            continue
        first, gaps = simulate(s, t, test, False, checked, 1200 / s.rps)
        checked += 1
        kept += first[int(len(first) * 0.95)] <= first_limit and sum(gaps) / len(gaps) <= gap_limit
    assert kept >= 36


def test_a_context_too_short_for_the_long_prompt_says_that_prompts_are_cut():
    # context 2,000 less 500 for the answer leaves 1,500; the long prompt has 3,500
    assert any("cut to 1,500 tokens" in s for s in run(gap=100, context=2000).steps)
    assert not any("cut to" in s for s in run().steps)
