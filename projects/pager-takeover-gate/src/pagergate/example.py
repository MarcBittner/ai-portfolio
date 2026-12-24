"""A small case in the upload format: four hours, one service, small enough to check by hand."""
from datetime import datetime, timedelta

TERRAFORM = '''resource "datadog_monitor" "results_late" {
  name    = "[lab-results] Results are late"
  type    = "query alert"
  message = "Results wait {{value}} s. https://runbooks.example.com/lab-results @pagerduty-sre"
  query   = "avg(last_10m):avg:lab.results.wait_seconds{service:lab-results} > 400"
  monitor_thresholds {
    critical = 400
  }
  tags = ["service:lab-results"]
}
'''


def pack() -> dict:
    start = datetime(2026, 9, 14, 9)
    rows = ["time,metric,tags,value,kind"]
    for n in range(240):
        stuck = 90 <= n < 150
        for site, value in (("a", 60), ("b", 600 if stuck else 60)):
            rows.append(f"{start + timedelta(minutes=n):%Y-%m-%d %H:%M},lab.results.wait_seconds,"
                        f"service:lab-results|site:{site},{value},gauge")
    return {"name": "lab-results", "tier": 1, "hours": 5, "terraform": TERRAFORM, "metrics": "\n".join(rows) + "\n",
            "incidents": "id,service,start,end,reported_by,reported_at,summary\n"
                         "INC-1,lab-results,2026-09-14 10:30,2026-09-14 11:30,community,2026-09-14 11:05,"
                         "Results of site b were stuck\n"}
