import pytest

from retrystorm.manifests import Facts, ManifestError, cap_waiting, parse, sample, set_attempts, shed_patch


def facts(**kw):
    return Facts(**{"rate": 280, "service_ms": 80, **kw})


def test_sample_reads_the_chain_from_the_files():
    got = parse(sample(), facts())
    edge, mesh = got.system.hops
    assert (edge.tries, edge.per_try, edge.timeout) == (3, 3.0, 10.0)
    assert (mesh.tries, mesh.per_try, mesh.timeout) == (3, 1.0, None)
    assert got.system.pool.slots_per_pod == 8 and got.system.pool.pods == 4
    assert got.system.pool.capacity == 400
    assert got.callers == 6


VS = """
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata: {name: q}
spec:
  hosts: [q]
  http:
  - route: [{destination: {host: q}}]
    RETRY
"""
DEPLOY = """
apiVersion: apps/v1
kind: Deployment
metadata: {name: q}
spec:
  replicas: 2
  template:
    metadata: {labels: {app: q}}
    spec:
      containers:
      - name: q
        command: [gunicorn, app:app, -w, "3", --threads=4, --backlog, "100"]
"""


def hop(retry):
    return parse(VS.replace("RETRY", retry) + "---" + DEPLOY, facts()).system.hops[0]


def test_istio_defaults_do_not_retry_a_timeout():
    h = hop("timeout: 2s")
    assert h.tries == 3 and h.timeout == 2 and h.per_try is None
    assert not h.retry_timeout and not h.retry_status


def test_retry_on_tokens():
    assert hop("retries: {attempts: 1, retryOn: '5xx'}").tries == 2
    five = hop("retries: {attempts: 1, retryOn: '5xx'}")
    assert five.retry_timeout and five.retry_status and five.retry_reset
    reset = hop("retries: {attempts: 1, retryOn: 'reset'}")
    assert reset.retry_timeout and not reset.retry_status
    code = hop("retries: {attempts: 1, retryOn: '503'}")
    assert code.retry_status and not code.retry_timeout
    assert hop("retries: {attempts: 0}").tries == 1


def test_pool_from_gunicorn_flags():
    pool = parse(DEPLOY, facts()).system.pool
    assert (pool.pods, pool.slots_per_pod, pool.backlog_per_pod) == (2, 12, 100)


@pytest.mark.parametrize(
    "text, words",
    [
        ("", "No Deployment"),
        ("a: [", "line"),
        ("- 1\n- 2", "No Deployment"),
        ("a: &x [1]\nb: *x", "anchors"),
        ("x" * 70_000, "64 KB"),
        (DEPLOY.replace("replicas: 2", "replicas: lots"), "replicas"),
        (DEPLOY.replace("gunicorn", "node"), "at once"),
        (DEPLOY.replace('"3"', '"0"'), "workers"),
        (VS.replace("RETRY", "timeout: soon") + "---" + DEPLOY, "soon"),
        (VS.replace("RETRY", "retries: {attempts: 500}") + "---" + DEPLOY, "attempts"),
    ],
)
def test_bad_input_says_what_is_wrong(text, words):
    with pytest.raises(ManifestError, match=words):
        parse(text, facts())


def test_slots_can_be_given_by_hand():
    got = parse(DEPLOY.replace("gunicorn", "node"), facts(slots_per_pod=5))
    assert got.system.pool.slots_per_pod == 5


def test_patches_change_one_document_and_read_back():
    text = sample()
    got = parse(text, facts())
    after = set_attempts(text, got, 0, 0)
    assert parse(after, facts()).system.hops[0].tries == 1
    untouched = [d for d in text.split("\n---\n") if "kind: Deployment" in d]
    assert all(d in after for d in untouched)

    capped = cap_waiting(text, got, connections=6, pending=47)
    pool = parse(capped, facts()).system.pool
    # Istio counts per calling proxy: six inference-api pods.
    assert (pool.conn_limit, pool.pending_limit) == (36, 282)


def test_shed_patch_is_a_fault_on_the_edge_route():
    text = sample()
    patch = shed_patch(text, parse(text, facts()), 0.9)
    assert "percentage" in patch and "value: 90" in patch and "httpStatus: 503" in patch
