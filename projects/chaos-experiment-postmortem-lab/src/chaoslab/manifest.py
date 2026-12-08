"""Experiment as code: a Chaos Mesh style custom resource plus its SLO abort rule, ready to commit to a GitOps repo."""

from __future__ import annotations

from . import sim

STEADY = f"success >= {sim.HYP_SUCCESS * 100:g}% and p99 <= {sim.HYP_P99_MS:g} ms"


def render(f: sim.Fault) -> str:
    dur = f"{sim.FAULT_LEN}m"
    sel = f"labelSelectors: {{app: {f.target}}}"
    if f.kind == "pod_kill":
        spec = f"kind: PodChaos\nspec:\n  action: pod-kill\n  mode: one\n  selector:\n    {sel}\n  duration: {dur}"
    elif f.kind == "latency":
        spec = f"kind: NetworkChaos\nspec:\n  action: delay\n  mode: all\n  selector:\n    {sel}\n  delay: {{latency: {f.value:g}ms}}\n  duration: {dur}"
    elif f.kind == "cpu_stress":
        spec = f"kind: StressChaos\nspec:\n  mode: all\n  selector:\n    {sel}\n  stressors: {{cpu: {{workers: 4, load: {int(f.value * 100)}}}}}\n  duration: {dur}"
    elif f.kind == "partition":
        spec = f"kind: NetworkChaos\nspec:\n  action: partition\n  mode: all\n  selector:\n    labelSelectors: {{zone: cloud}}\n  direction: both\n  target:\n    selector:\n      labelSelectors: {{zone: onprem}}\n  duration: {dur}"
    else:
        spec = f"kind: PodChaos\nspec:\n  action: pod-failure\n  mode: all\n  selector:\n    labelSelectors: {{topology.kubernetes.io/zone: az-{f.target}}}\n  duration: {dur}"
    head, rest = spec.split("\n", 1)
    return (f"apiVersion: chaos-mesh.org/v1alpha1\n{head}\nmetadata:\n  name: {f.id}\n  labels: {{experiment: steady-state}}\n  annotations:\n    hypothesis: \"{STEADY}\"\n{rest}\n"
            f"---\n# abort rule: stop the experiment when the fast burn alert fires\nalert: ChaosAbortFastBurn\nexpr: (1 - sli:success:ratio_rate1m) / {1 - sim.SLO_TARGET:.3f} > {sim.PAGE_BURN:g}\nfor: {sim.GUARD_MINUTES}m\nannotations: {{action: delete chaos/{f.id}}}\n")
