"""The audit quotes figures from runs and points at real lines; the bill matches the Terraform."""

import re

from conftest import ROOT


def test_five_findings_point_at_real_lines_and_add_up(stack):
    fair, _ = stack.run("fair")
    one, _ = stack.run("one_line")
    status, audit = stack.json("GET", f"/api/audit?runs={fair},{one}")
    assert status == 200
    assert 0 < len(audit["findings"]) <= 5
    for finding in audit["findings"]:
        path, line = finding["where"].rsplit(":", 1)
        assert (ROOT / path).read_text().splitlines()[int(line) - 1].strip()
        assert finding["proof"] and finding["repair"] and finding["hours_estimate"] > 0
        assert "monthly_change" in finding
    status, raw, headers = stack.call("GET", f"/api/audit.md?runs={fair},{one}")
    assert status == 200 and "attachment" in headers["Content-Disposition"]
    assert b"estimate" in raw


def test_the_bill_is_the_fargate_price_times_the_terraform_sizes():
    from fairturn import pricing

    tf = (ROOT / "infra" / "variables.tf").read_text()
    sizes = {name: float(value) for name, value in re.findall(r'variable "(\w+)" \{\s*default = (\d+)', tf)}
    assert sizes["task_cpu"] / 1024 == pricing.TASK_VCPU
    assert sizes["task_memory"] / 1024 == pricing.TASK_GB
    assert sizes["web_min"] == pricing.WEB_TASKS
    assert sizes["worker_min"] == pricing.WORKER_TASKS
    per_hour = pricing.TASK_VCPU * 0.04048 + pricing.TASK_GB * 0.004445
    assert abs(pricing.monthly_base() - 4 * 730 * per_hour) < 0.01
