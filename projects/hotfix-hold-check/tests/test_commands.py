import pytest
import yaml

from fixhold import samples
from fixhold.bundle import load_objects
from fixhold.commands import carry_out, parse, parse_fix
from fixhold.errors import InputError
from fixhold.gitpatch import hotfix, write
from fixhold.merge import ref


def objects(sample_id):
    return {ref(o): o for o in load_objects(samples.get(sample_id)["git"], "git")}


def after(sample_id, line, previous=None):
    objs = objects(sample_id)
    key = carry_out(parse(line)[0], objs, previous or {})
    return objs[key]


def in_git(git, line, previous=None):
    """The edited file as text, its diff, and whether the layout was kept."""
    before = {ref(o): o for o in load_objects(git, "git")}
    objs, diff, kept = hotfix(git, before, parse(line), previous or {})
    return write(git, before, objs)[0], diff, kept


def container(obj):
    return obj["spec"]["template"]["spec"]["containers"][0]


def test_set_commands_change_what_kubectl_changes():
    assert container(after("intake-oom", "kubectl set image deploy/evidence-intake intake=x:1"))["image"] == "x:1"
    res = container(after("intake-oom", "kubectl set resources deployment evidence-intake --limits=cpu=1,memory=2Gi"))
    assert res["resources"] == {"requests": {"cpu": "250m", "memory": "512Mi"}, "limits": {"memory": "2Gi", "cpu": "1"}}
    env = container(after("gateway-env", "kubectl set env deployment/collector-gateway A=1 LISTEN-"))["env"]
    assert env == [{"name": "A", "value": "1"}]


def test_the_three_patch_types():
    deploy = "kubectl patch deployment evidence-intake "
    strategic = after("intake-oom", deploy + """-p '{"spec":{"template":{"spec":{"containers":
        [{"name":"intake","image":"x:2"}]}}}}'""".replace("\n", ""))
    assert container(strategic)["image"] == "x:2" and container(strategic)["resources"]
    merged = after("case-api-freeze", """kubectl patch cm case-api --type=merge -p '{"data":{"LOG_LEVEL":null}}'""")
    assert merged["data"] == {"DB_POOL_MAX": "10"}
    line = deploy + """--type json -p '[{"op":"replace","path":"/spec/replicas","value":5}]'"""
    assert after("intake-oom", line)["spec"]["replicas"] == 5


@pytest.mark.parametrize(("line", "says"), [
    ("kubectl apply -f fix.yaml", "cannot be replayed"),
    ("kubectl edit deployment/x", "cannot be replayed"),
    ("rm -rf /", "starts with kubectl"),
    ("kubectl scale deployment/evidence-intake --replicas=-1", "--replicas=N"),
    ("kubectl scale deployment/nope --replicas=3", "not in the"),
    ("kubectl -n other scale deployment/evidence-intake --replicas=3", "namespace evidence-intake"),
    ("kubectl set image deployment/evidence-intake web=x", "no container 'web'"),
    ("kubectl rollout undo deployment/evidence-intake", "Previous Git manifests"),
    ("kubectl patch deployment evidence-intake -p '{bad'", "not valid JSON"),
    ("kubectl set env deployment/evidence-intake 'A=1", "No closing quotation"),
    ("wait soon", "write wait"),
])
def test_what_cannot_be_replayed_is_refused_with_a_reason(line, says):
    with pytest.raises(InputError, match=says):
        carry_out(parse(line)[0], objects("intake-oom"), {})


def test_the_fix_box_takes_kubectl_only():
    with pytest.raises(InputError, match="belongs in the runbook"):
        parse_fix("argocd app sync x")
    with pytest.raises(InputError):
        parse_fix("  # nothing\n")


def test_the_git_change_touches_only_its_own_lines():
    s = samples.get("intake-oom")
    text, diff, kept = in_git(s["git"], s["fix"])
    assert kept and "# sized in the spring load test" in text
    moved = [line for line in diff.splitlines() if line[:1] in "+-" and line[:3] not in ("+++", "---")]
    assert len(moved) == 4


def test_the_git_change_can_add_entries_and_blocks():
    s = samples.get("gateway-env")
    text, _, kept = in_git(s["git"], s["fix"])
    want = [{"name": "LISTEN", "value": ":8443"}, {"name": "GODEBUG", "value": "http2server=0"}]
    assert kept and container(yaml.safe_load(text))["env"] == want
    text, _, kept = in_git(samples.get("intake-oom")["git"], "kubectl set env deploy/evidence-intake A=yes B=2")
    assert kept and container(yaml.safe_load(text))["env"] == [{"name": "A", "value": "yes"}, {"name": "B", "value": "2"}]


def test_the_git_change_falls_back_to_a_full_rewrite_when_lines_cannot_be_kept():
    git = samples.get("gateway-env")["git"]
    text, diff, kept = in_git(git, "kubectl set env deploy/collector-gateway LISTEN-")
    assert "env" not in container(yaml.safe_load(text)) and "-" in diff
    assert kept
    two = git.replace('              value: ":8443"\n', '              value: ":8443"\n            - {name: B, value: "2"}\n')
    text, _, kept = in_git(two, "kubectl set env deploy/collector-gateway LISTEN-")
    assert not kept and container(yaml.safe_load(text))["env"] == [{"name": "B", "value": "2"}]


def test_nothing_to_carry_is_said():
    with pytest.raises(InputError, match="already declares"):
        in_git(samples.get("intake-oom")["git"], "kubectl scale deploy/evidence-intake --replicas=3")
