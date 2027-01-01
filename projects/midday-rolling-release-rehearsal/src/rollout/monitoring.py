"""Write the Prometheus configuration and alert rules for one run, and talk to Prometheus."""

import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

RULES = """groups:
- name: rollout
  rules:
  - alert: NewVersionErrorRate
    expr: |
      (
        sum(rate(lb_requests_total{{version="{new}",outcome="failed"}}[3s]))
          / sum(rate(lb_requests_total{{version="{new}"}}[3s]))
        - (sum(rate(lb_requests_total{{version="{old}",outcome="failed"}}[3s]))
             / (sum(rate(lb_requests_total{{version="{old}"}}[3s])) > 0) or vector(0))
      ) > {limit}
      and on() sum(increase(lb_requests_total{{version="{new}"}}[3s])) >= 20
    for: 1s
    annotations:
      summary: "The new version fails more than the old one by over {percent} points"
  - alert: MemoryGrowing
    expr: app_held_bytes > 1900000
    for: 1s
    annotations:
      summary: "A server holds more than 1.9 MB it never gives back"
"""

CONFIG = """global:
  scrape_interval: 500ms
  scrape_timeout: 400ms
  evaluation_interval: 500ms
rule_files: [rules.yml]
scrape_configs:
- job_name: balancer
  static_configs: [{{targets: ["127.0.0.1:{admin}"]}}]
- job_name: servers
  static_configs: [{{targets: [{servers}]}}]
"""


def binary():
    found = os.environ.get("PROMETHEUS_BIN") or shutil.which("prometheus")
    if not found:
        raise RuntimeError("Prometheus not found: set PROMETHEUS_BIN")
    return found


class Prometheus:
    def __init__(self, work, port, admin_port, server_ports, new, old, limit_percent):
        self.work = Path(work)
        self.url = f"http://127.0.0.1:{port}"
        (self.work / "rules.yml").write_text(
            RULES.format(new=new, old=old, limit=limit_percent / 100, percent=limit_percent)
        )
        servers = ", ".join(f'"127.0.0.1:{p}"' for p in server_ports)
        (self.work / "prometheus.yml").write_text(CONFIG.format(admin=admin_port, servers=servers))
        with open(self.work / "prometheus.log", "wb") as log:
            self.process = subprocess.Popen(
                [binary(), f"--config.file={self.work}/prometheus.yml", f"--storage.tsdb.path={self.work}/tsdb",
                 f"--web.listen-address=127.0.0.1:{port}", "--query.max-concurrency=2", "--log.level=warn"],
                stdout=log, stderr=log,
                # Keep the memory of a short-lived Prometheus small.
                env={**os.environ, "GOMEMLIMIT": "30MiB", "GOGC": "30", "GOMAXPROCS": "1"},
            )

    def wait_ready(self, seconds=15):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            try:
                with urlopen(self.url + "/-/ready", timeout=1):
                    return
            except OSError:
                if self.process.poll() is not None:
                    break
                time.sleep(0.1)
        raise RuntimeError("Prometheus did not start: " + (self.work / "prometheus.log").read_text()[-400:])

    def query(self, expr):
        with urlopen(f"{self.url}/api/v1/query?{urlencode({'query': expr})}", timeout=5) as answer:
            return json.load(answer)["data"]["result"]

    def total(self, expr):
        result = self.query(expr)
        return int(float(result[0]["value"][1])) if result else 0

    def close(self):
        self.process.terminate()
        try:
            self.process.wait(5)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
