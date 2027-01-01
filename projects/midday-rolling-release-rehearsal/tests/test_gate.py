import importlib.util
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from rollout import lab
from rollout.monitoring import Prometheus

spec = importlib.util.spec_from_file_location(
    "gate_rule", Path(__file__).parents[1] / "src/rollout/ansible/module_utils/gate_rule.py"
)
gate_rule = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate_rule)


def test_healthy_batch_with_enough_traffic_passes():
    assert gate_rule.decide(requests=120, least=80, alerts=[]) == "pass"


def test_a_firing_alert_stops_the_rollout():
    assert gate_rule.decide(requests=120, least=80, alerts=["NewVersionErrorRate"]) == "fail"


def test_too_little_traffic_is_never_a_pass():
    assert gate_rule.decide(requests=57, least=80, alerts=[]) == "not_enough"


def test_too_little_traffic_decides_nothing_even_with_an_alert():
    assert gate_rule.decide(requests=57, least=80, alerts=["NewVersionErrorRate"]) == "not_enough"


def test_a_missed_scrape_never_makes_the_count_negative(tmp_path):
    down = threading.Event()

    class Metrics(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(503 if down.is_set() else 200)
            self.send_header("Content-Type", "text/plain; version=0.0.4")
            self.end_headers()
            self.wfile.write(b'lb_requests_total{version="2.4"} 1000\n')

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Metrics)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = lab.free_ports(1)[0]
    prometheus = Prometheus(tmp_path, port, server.server_port, [], "2.4", "2.3", 5)
    try:
        prometheus.wait_ready()
        time.sleep(10)
        assert prometheus.total('lb_requests_total{version="2.4"}') == 1000
        down.set()
        time.sleep(1.5)
        assert prometheus.total(gate_rule.counted_in_window('lb_requests_total{version="2.4"}', 3)) >= 0
    finally:
        prometheus.close()
        server.shutdown()
