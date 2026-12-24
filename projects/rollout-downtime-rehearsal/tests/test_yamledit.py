import pytest
import yaml

from rehearsal.manifests import BundleError
from rehearsal.yamledit import apply_edits, set_value

TEXT = """# rendered by the chart
kind: Deployment
spec:
  # keep in step with the budget
  replicas: 3   # small on purpose
  template:
    spec:
      containers:
        - name: web   # the app
          image: web:1

          args:
            - serve
---
kind: Application
spec:
  syncPolicy:
    syncOptions: [CreateNamespace=true]
"""


def test_a_scalar_changes_in_place_and_every_comment_stays():
    out = set_value(TEXT, 0, ["spec", "replicas"], 8)
    assert out == TEXT.replace("replicas: 3 ", "replicas: 8 ")


def test_missing_parents_are_added_at_the_right_indent():
    out = set_value(TEXT, 0, ["spec", "strategy", "rollingUpdate", "maxUnavailable"], 0)
    first = next(yaml.safe_load_all(out))
    assert first["spec"]["strategy"] == {"rollingUpdate": {"maxUnavailable": 0}}
    assert first["spec"]["template"]["spec"]["containers"][0]["args"] == ["serve"]
    assert [line for line in TEXT.splitlines() if line not in out.splitlines()] == []


def test_a_key_goes_into_a_container_that_starts_with_a_dash():
    probe = {"httpGet": {"path": "/readyz", "port": 8080}, "periodSeconds": 5}
    out = set_value(TEXT, 0, ["spec", "template", "spec", "containers", 0, "readinessProbe"], probe)
    container = next(yaml.safe_load_all(out))["spec"]["template"]["spec"]["containers"][0]
    assert container == {"name": "web", "image": "web:1", "args": ["serve"], "readinessProbe": probe}


def test_flow_style_lists_and_mappings_can_grow():
    out = set_value(TEXT, 1, ["spec", "syncPolicy", "syncOptions", "-"], "RespectIgnoreDifferences=true")
    assert "syncOptions: [CreateNamespace=true, RespectIgnoreDifferences=true]" in out
    flow = "kind: Deployment\nspec: {strategy: {rollingUpdate: {maxSurge: 1}}}\n"
    out = set_value(flow, 0, ["spec", "strategy", "rollingUpdate", "maxUnavailable"], 0)
    assert yaml.safe_load(out)["spec"]["strategy"]["rollingUpdate"] == {"maxSurge": 1, "maxUnavailable": 0}


@pytest.mark.parametrize(
    "text",
    [
        "spec:\n  a: 1",
        "spec:\n  a:\n  b: 2\n",
        "spec:\n  text: |\n    one\n    two\n\n  list:\n  - x: 1\n    y: 2\n",
        "spec: {}\n",
        "spec:\n",
        "spec:\r\n  a: 1\r\n",
    ],
)
def test_awkward_layouts_still_parse_to_the_same_thing_plus_the_edit(text):
    before = yaml.safe_load(text)
    expected = {"spec": {**(before["spec"] or {}), "a": {"new": [1]}}}
    assert yaml.safe_load(set_value(text, 0, ["spec", "a"], {"new": [1]})) == expected


def test_an_edit_that_cannot_be_placed_is_refused_not_guessed():
    with pytest.raises(BundleError):
        apply_edits("spec: text\n", [(0, ["spec", "a"], 1)])
