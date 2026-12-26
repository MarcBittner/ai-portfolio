from math import inf

import pytest

from coldstart.clock import loops, next_try, play
from coldstart.files import Refused, image_host, read
from coldstart.fixes import Fix, look, patch, search
from coldstart.rules import asks, matches, needs, skips_proxy

ALL = {"exempt", "ignore", "direct", "move", "secret", "nowait"}
DAYS = dict.fromkeys(ALL, 1.0)


def work(name, ns="a", kind="Deployment", image="reg.example/x:1", pod=""):
    return (f"apiVersion: apps/v1\nkind: {kind}\nmetadata: {{name: {name}, namespace: {ns}}}\nspec:\n  template:\n"
            f"    metadata: {{labels: {{app: {name}}}}}\n    spec:\n{pod}      containers:\n        - name: main\n          image: {image}\n")


def service(name, ns="a", host=""):
    ann = f", annotations: {{external-dns.alpha.kubernetes.io/hostname: {host}}}" if host else ""
    return f"apiVersion: v1\nkind: Service\nmetadata: {{name: {name}, namespace: {ns}{ann}}}\nspec: {{selector: {{app: {name}}}}}\n"


def hook(service_name, ns="a", extra=""):
    return ("apiVersion: admissionregistration.k8s.io/v1\nkind: ValidatingWebhookConfiguration\nmetadata: {name: h}\nwebhooks:\n"
            f"  - name: check.example\n    clientConfig: {{service: {{name: {service_name}, namespace: {ns}}}}}\n"
            f"    rules: [{{apiGroups: [''], operations: [CREATE], resources: [pods]}}]\n{extra}")


def files(*docs):
    return "---\n".join(docs)


def start(text, fixes=(), seconds=None, hard=frozenset(), boot="boot.example"):
    return look(read(text), fixes, seconds or {}, hard, boot)


@pytest.mark.parametrize(("phase", "ready", "expected"), [
    ("image", 0, 0), ("image", 5, 10), ("image", 10, 10), ("image", 31, 70), ("image", 311, 610), ("image", 611, 910),
    ("mount", 1, 1.5), ("init", 31, 31), ("admission", 0.006, 0.015), ("admission", 82, 163.835),
])
def test_a_waiting_pod_starts_at_its_next_try_not_when_the_other_side_is_up(phase, ready, expected):
    # Image tries by hand: 0, 10, 30, 70, 150, 310, then each 300 s. Admission: 5 ms, doubling, so 0.005 * (2^n - 1).
    assert next_try(phase, 0, ready) == pytest.approx(expected)


def test_a_checker_that_must_approve_its_own_pod_never_starts():
    s = start(files(work("check"), service("check"), hook("check"), work("shop")))
    assert s.ready == {"a/check": inf, "a/shop": inf}
    assert [x["members"] for x in s.loops] == [["a/check"]]
    assert s.loops[0]["behind"] == ["a/shop"]


@pytest.mark.parametrize("extra", [
    "    failurePolicy: Ignore\n",
    "    namespaceSelector: {matchExpressions: [{key: kubernetes.io/metadata.name, operator: NotIn, values: [a]}]}\n",
    "    objectSelector: {matchLabels: {check: 'yes'}}\n",
])
def test_a_checker_that_does_not_see_the_pod_holds_nothing(extra):
    assert start(files(work("check"), service("check"), hook("check", extra=extra))).ready == {"a/check": 60}


def test_a_checker_for_updates_or_other_objects_does_not_count():
    text = files(work("check"), service("check"), hook("check"))
    assert start(text.replace("[CREATE]", "[UPDATE]")).ready["a/check"] == 60
    assert start(text.replace("[pods]", "[secrets]")).ready["a/check"] == 60


def test_the_chain_is_timed_by_hand():
    # The registry is up at 40 s. The app tries its image at 0, 10, 30, 70, so it starts at 70 and is ready at 70 + 25.
    text = files(work("registry", image="outside.example/r:1"), service("registry", host="reg.example"), work("app"))
    s = start(text, seconds={"a/registry": 40, "a/app": 25})
    assert s.ready == {"a/registry": 40, "a/app": 95}
    assert s.steps["a/app"][0] | {"why": "", "line": 0} == {
        "phase": "image", "from": 0, "up": 40, "to": 70, "on": ["a/registry"], "rule": "image", "why": "", "line": 0}


def test_a_service_with_two_workloads_is_up_when_the_first_one_is():
    a, b = work("r1", image="o.example/r:1"), work("r2", image="reg.example/r:1")
    text = files(a, b, service("r1", host="reg.example").replace("app: r1", "tier: r")).replace("labels: {app: r", "labels: {tier: r, app: r")
    assert start(text, seconds={"a/r1": 10}).ready == {"a/r1": 10, "a/r2": 10 + 60}


NODES = """apiVersion: bootstrap.cluster.x-k8s.io/v1beta1
kind: KubeadmConfigTemplate
metadata: {name: n}
spec:
  template:
    spec:
      files:
        - path: /etc/systemd/system/containerd.service.d/http-proxy.conf
          content: |
            [Service]
            Environment="HTTPS_PROXY=http://egress.example:3128"
"""


def test_an_egress_gateway_that_pulls_its_own_image_through_itself():
    text = files(NODES, work("gateway", image="quay.io/g:1"), service("gateway", host="egress.example"))
    s = start(text)
    assert [n.rule for n in s.loops[0]["links"]] == ["proxy"]
    changed = patch(read(text), [Fix("direct", "quay.io")], "")
    assert '            Environment="NO_PROXY=quay.io"\n' in changed
    assert start(changed).ready == {"a/gateway": 60}


@pytest.mark.parametrize(("host", "skip", "expected"), [
    ("quay.io", ["quay.io"], True), ("cdn.quay.io", ["quay.io"], True), ("quay.io", [".quay.io"], False), ("cdn.quay.io", [".quay.io"], True),
    ("notquay.io", ["quay.io"], False), ("quay.io:443", ["quay.io"], True), ("a.b", ["*"], True), ("a.b", ["", "10.0.0.0/8"], False),
])
def test_no_proxy_follows_the_rules_of_the_container_runtime(host, skip, expected):
    assert skips_proxy(host, skip) is expected


def test_pod_network():
    mount = "      volumes: [{name: c, hostPath: {path: /etc/cni/net.d}}]\n"
    good = "      hostNetwork: true\n      tolerations: [{operator: Exists}]\n" + mount
    assert start(files(work("net", kind="DaemonSet", pod=good), work("app"))).ready == {"a/net": 60, "a/app": 120}
    s = start(files(work("net", kind="DaemonSet", pod=mount), work("app")))
    assert s.ready == {"a/net": inf, "a/app": inf}
    assert "does not tolerate" in s.loops[0]["links"][0].why


def test_a_device_a_disk_and_a_secret_each_wait_for_what_provides_them():
    plugin = work("gpu", kind="DaemonSet", pod="      volumes: [{name: d, hostPath: {path: /var/lib/kubelet/device-plugins}}]\n")
    disk = work("disk", kind="DaemonSet", pod="      volumes: [{name: d, hostPath: {path: /var/lib/kubelet/plugins/fast.example/x}}]\n")
    cls = "kind: StorageClass\nmetadata: {name: fast}\nprovisioner: fast.example\n"
    model = work("model").rstrip("\n") + "\n          resources: {limits: {nvidia.com/gpu: 1}}\n"
    db = work("db", kind="StatefulSet") + "  volumeClaimTemplates: [{spec: {storageClassName: fast}}]\n"
    s = start(files(plugin, disk, cls, model, db))
    assert s.ready["a/model"] == 120
    assert s.ready["a/db"] == pytest.approx(63.5 + 60)  # mount tries: 0, 0.5, 1.5, 3.5, 7.5, 15.5, 31.5, 63.5


WAIT = "      initContainers:\n        - name: wait\n          image: o.example/b:1\n          command: [sh, -c, 'until nc -z {0}.a.svc 80; do sleep 1; done']\n"


def test_a_sidecar_that_names_a_partner_does_not_hold_the_pod():
    # An init container with restartPolicy: Always is a sidecar. Kubernetes goes on once it runs, whatever it calls.
    sidecar = WAIT.format("y").replace("          command:", "          restartPolicy: Always\n          command:")
    text = files(work("x", pod=sidecar), service("x"), work("y", pod=WAIT.format("x")), service("y"))
    assert start(text).loops == [] and start(text).ready["a/x"] == 60
    assert [a["id"] for a in asks(read(text))] == ["a/x>a/y"]
    assert start(text, hard=frozenset({"a/x>a/y"})).loops


def test_an_image_that_is_already_on_the_machine_is_not_pulled():
    text = files(work("registry", image="reg.example/r:1\n          imagePullPolicy: Never"), service("registry", host="reg.example"))
    s = start(text)
    assert s.ready == {"a/registry": 60}
    assert any("imagePullPolicy: Never" in x and "a/registry" in x for x in s.outside)


def test_two_that_wait_for_each_other_and_a_third_behind_them():
    text = files(work("x", pod=WAIT.format("y")), service("x"), work("y", pod=WAIT.format("x")), service("y"), work("z", pod=WAIT.format("x")))
    s = start(text)
    assert [(x["members"], x["behind"]) for x in s.loops] == [(["a/x", "a/y"], ["a/z"])]
    found, cut = search(read(text), s, ALL, DAYS, {}, frozenset(), "boot.example")
    assert not cut
    assert {f.a for f in found[0].fixes} <= {"a/x", "a/y"} and len(found[0].fixes) == 1


def test_the_search_finds_the_cheapest_set_and_never_one_that_is_not_allowed():
    text = files(work("check"), service("check"), hook("check"), work("registry", ns="r"), service("registry", ns="r", host="reg.example"))
    s = start(text)
    # Both pods need the check and an image from the registry. Cheapest by hand: let everything pass (0.5) and move the registry's own image (1).
    found, _ = search(read(text), s, ALL, DAYS | {"ignore": 0.5}, {}, frozenset(), "boot.example")
    assert {f.kind for f in found[0].fixes} == {"ignore", "move"}
    found, _ = search(read(text), s, ALL - {"ignore"}, DAYS, {}, frozenset(), "boot.example")
    assert sorted((f.kind, f.b) for f in found[0].fixes) == [("exempt", "a"), ("exempt", "r"), ("move", "reg.example")]
    assert search(read(text), s, {"exempt"}, DAYS, {}, frozenset(), "boot.example")[0] == []


@pytest.mark.parametrize("selector", [
    "", "    namespaceSelector: {}\n", "    # keep\n    namespaceSelector:\n      matchLabels: {}\n    # after\n",
    "    namespaceSelector:\n      matchExpressions:\n        - {key: kubernetes.io/metadata.name, operator: NotIn, values: [b]}\n",
])
def test_the_edit_for_a_checker_keeps_what_was_there(selector):
    text = files(work("check"), service("check"), hook("check", extra=selector + "    sideEffects: None\n"), work("late", ns="c"))
    changed = patch(read(text), [Fix("exempt", "check.example", "a")], "")
    s = start(changed)
    assert s.ready["a/check"] == 60
    assert s.steps["c/late"][0]["phase"] == "admission"
    assert changed.count("#") == text.count("#")
    assert ("- b" in changed) == ("[b]" in selector)


def test_edits_in_one_line_style_and_at_the_end_of_the_file():
    text = files(service("check"), hook("check"), work("check")).replace(
        hook("check"), "{kind: ValidatingWebhookConfiguration, metadata: {name: h}, webhooks: [{name: check.example, clientConfig: "
        "{service: {name: check, namespace: a}}, rules: [{apiGroups: [''], operations: ['*'], resources: ['*']}]}]}\n")
    assert start(text).ready["a/check"] == inf
    for f in (Fix("exempt", "check.example", "a"), Fix("ignore", "check.example")):
        assert start(patch(read(text), [f], "")).ready["a/check"] == 60
    text = files(service("x"), work("x")).rstrip("\n") + "\n      " + WAIT.format("x").strip()
    assert start(text).ready["a/x"] == inf
    changed = patch(read(text), [Fix("nowait", "a/x", "wait")], "")
    assert "initContainers" not in changed and start(changed).ready == {"a/x": 60}


def test_images_and_selectors():
    assert [image_host(x) for x in ("nginx", "team/app:1", "quay.io/a/b", "localhost/x", "reg:5000/x")] == ["docker.io", "docker.io", "quay.io", "localhost", "reg:5000"]
    text = files(work("web", image="nginx:1"))
    assert "image: boot.example/library/nginx:1" in patch(read(text), [Fix("move", "a/web", "docker.io")], "boot.example")
    assert matches({"matchExpressions": [{"key": "x", "operator": "DoesNotExist"}]}, {"y": "1"})
    assert not matches({"matchExpressions": [{"key": "x", "operator": "In", "values": ["1"]}]}, {"x": "2"})


@pytest.mark.parametrize(("text", "says"), [
    ("", "no Deployment"), ("a: [1", "not valid YAML"), ("a: {{ .Values.x }}", "helm template"), ("a: &x 1\nb: *x", "alias"),
    ("[" * 60 + "]" * 60, "deeper"), ("kind: Deployment\nmetadata: {name: x}", "containers"), (files(work("x"), work("x")), "twice"),
])
def test_files_that_cannot_be_read_are_refused_with_the_reason(text, says):
    with pytest.raises(Refused, match=says):
        read(text)


def test_what_is_not_in_the_files_is_taken_as_up_and_named():
    _, outside = needs(read(files(work("x"), hook("gone"))))
    assert any("check.example" in x for x in outside)
    assert "The registry reg.example." in outside
    p = read(files(work("x"), "kind: Pod\nmetadata: {name: lone}\n"))
    assert "not made again" in p.notes[0]


def test_a_loop_is_named_once_and_a_free_workload_is_in_none():
    ready, _ = play(["a", "b"], [], {})
    assert loops([], ready) == [] and ready == {"a": 60, "b": 60}
