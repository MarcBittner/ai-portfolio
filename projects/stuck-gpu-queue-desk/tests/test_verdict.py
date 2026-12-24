"""The verdict against cases worked out by hand."""

from stuckqueue.advise import Pool, Stream, verdict


def pool(rate, gpus=10, attempts=3, webhook_rate=0.0):
    streams = [Stream("image", "sync", rate, 2.0)]
    if webhook_rate:
        streams.append(Stream("video", "webhook", webhook_rate, 30.0))
    return Pool(streams=streams, gpus=gpus, timeout_s=30, attempts=attempts, backoff_s=2)


def test_queue_feeds_itself_when_retries_need_more_than_the_pool():
    # 4 callers/s x 2 s = 8 GPUs. Three attempts each: 24 GPUs, against 10.
    # Queue of 1000 GPU-seconds over 10 GPUs is a 100 s wait, past the 30 s timeout.
    v = verdict(pool(4), queue_gpu_s=1000)
    assert (v.kind, v.fresh_gpus, v.retry_gpus, v.wait_s, v.eta_s) == ("feeds_itself", 8, 24, 100, None)


def test_same_load_with_a_short_queue_clears():
    # 200 GPU-seconds is a 20 s wait: nobody has timed out yet, 2 GPUs are free, 200 / 2 = 100 s.
    v = verdict(pool(4), queue_gpu_s=200)
    assert (v.kind, v.eta_s) == ("clears", 100)


def test_one_attempt_per_caller_clears_even_when_the_queue_is_long():
    # 1000 / (10 - 8) = 500 s.
    v = verdict(pool(4, attempts=1), queue_gpu_s=1000)
    assert (v.kind, v.eta_s) == ("clears", 500)


def test_too_little_hardware_is_a_shortage_whatever_the_retries():
    # 6 x 2 = 12 GPUs of first attempts against 10.
    v = verdict(pool(6, attempts=1), queue_gpu_s=0)
    assert (v.kind, v.fresh_gpus, v.eta_s) == ("shortage", 12, None)


def test_webhook_work_counts_once_because_nobody_retries_it():
    # Sync 3 x 2 = 6, video 0.1 x 30 = 3. Fresh 9, with retries 18 + 3 = 21.
    v = verdict(pool(3, webhook_rate=0.1), queue_gpu_s=1000)
    assert (v.fresh_gpus, v.retry_gpus) == (9, 21)


def test_no_gpus_is_a_shortage():
    assert verdict(pool(1, gpus=0), queue_gpu_s=50).kind == "shortage"
