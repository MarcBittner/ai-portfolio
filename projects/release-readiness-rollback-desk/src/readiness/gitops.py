"""The manifests the team would commit. Thresholds come from burn.py, so the page and the YAML cannot drift."""

from __future__ import annotations

from .burn import ABORT_BURN, LONG, PAGE_BURN, SHORT, SLOS, STEPS
from .data import IMAGE, SERVICE


def _metric(slo: str, window: int) -> str:
    return (f'sum(rate(slo_bad_total{{service="{SERVICE}",slo="{slo}",track="canary"}}[{window}m]))'
            f' / sum(rate(slo_events_total{{service="{SERVICE}",slo="{slo}",track="canary"}}[{window}m]))')


def prometheus_rule() -> str:
    lines = ["apiVersion: monitoring.coreos.com/v1", "kind: PrometheusRule", f"metadata: {{name: {SERVICE}-burn}}",
             "spec:", "  groups:", f"    - name: {SERVICE}-slo-burn", "      rules:"]
    for key, slo in SLOS.items():
        budget = round(1 - slo["objective"], 4)
        for severity, rate in (("page", PAGE_BURN), ("ticket", ABORT_BURN)):
            lines += [f"        - alert: {key}_burn_{severity}",
                      "          expr: >-",
                      f"            ({_metric(key, LONG)} > {rate} * {budget})",
                      f"            and ({_metric(key, SHORT)} > {rate} * {budget})",
                      f"          labels: {{severity: {severity}}}"]
    return "\n".join(lines) + "\n"


def analysis_template() -> str:
    lines = ["apiVersion: argoproj.io/v1alpha1", "kind: AnalysisTemplate", f"metadata: {{name: {SERVICE}-burn-gate}}", "spec:", "  metrics:"]
    for key, slo in SLOS.items():
        limit = round(ABORT_BURN * (1 - slo["objective"]), 4)
        lines += [f"    - name: {key}", "      interval: 1m", "      failureLimit: 0",
                  f"      failureCondition: result[0] >= {limit} && result[1] >= {limit}",
                  "      provider:", "        prometheus:", "          address: http://prometheus.monitoring:9090", "          query: >-",
                  f"            label_replace({_metric(key, LONG)}, \"w\", \"long\", \"\", \"\")",
                  f"            or label_replace({_metric(key, SHORT)}, \"w\", \"short\", \"\", \"\")"]
    return "\n".join(lines) + "\n"


def rollout_yaml(release: dict) -> str:
    lines = ["apiVersion: argoproj.io/v1alpha1", "kind: Rollout", f"metadata: {{name: {SERVICE}}}", "spec:", "  replicas: 10", "  strategy:", "    canary:",
             f"      analysis: {{templates: [{{templateName: {SERVICE}-burn-gate}}]}}", "      steps:"]
    for i, (start, w) in enumerate(STEPS[:-1]):
        lines += [f"        - setWeight: {w}", f"        - pause: {{duration: {STEPS[i + 1][0] - start}m}}"]
    lines += ["  template:", "    spec:", "      containers:", f"        - name: {SERVICE}", f"          image: {IMAGE}@{release['digest']}"]
    return "\n".join(lines) + "\n"


def application(release: dict) -> str:
    auto = "" if release["target"] == "customer-managed" else "  syncPolicy:\n    automated: {prune: true, selfHeal: true}\n"
    return (f"apiVersion: argoproj.io/v1alpha1\nkind: Application\nmetadata: {{name: {SERVICE}, namespace: argocd}}\nspec:\n  project: production\n"
            f"  source: {{repoURL: https://git.example.internal/platform/gitops.git, path: apps/{SERVICE}, targetRevision: main}}\n"
            f"  destination: {{name: {release['target']}, namespace: {SERVICE}}}\n{auto}")


def revert_diff(release: dict) -> str:
    return (f"--- a/apps/{SERVICE}/rollout.yaml\n+++ b/apps/{SERVICE}/rollout.yaml\n@@ revert: {release['sha']} failed the burn gate @@\n"
            f"-          image: {IMAGE}@{release['digest']}\n+          image: {IMAGE}@{release['prev_digest']}\n")


def manifests(release: dict) -> dict[str, str]:
    return {"application.yaml": application(release), "rollout.yaml": rollout_yaml(release),
            "analysis-template.yaml": analysis_template(), "prometheus-rule.yaml": prometheus_rule()}
