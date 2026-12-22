"""DogStatsD request metrics with Datadog unified service tags. Silent unless DD_AGENT_HOST is set."""

import os
import socket


def emit(status: int, seconds: float, env=os.environ) -> None:
    host = env.get("DD_AGENT_HOST")
    if not host:
        return
    tags = (f"env:{env.get('DD_ENV', 'dev')},service:{env.get('DD_SERVICE', 'golden-path')},"
            f"version:{env.get('DD_VERSION', '1.0.0')},status:{status // 100}xx")
    payload = f"http.requests:1|c|#{tags}\nhttp.request.duration:{seconds:.4f}|d|#{tags}"
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.sendto(payload.encode(), (host, int(env.get("DD_DOGSTATSD_PORT", "8125"))))
    except OSError:
        pass
