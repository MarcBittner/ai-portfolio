"""POSTs one test message. It stands in for curl, which the image does not have; the hosts file stands in for DNS.

Prints the answer: Success, Refused, No answer or Timed out. Standard library only, started with `python3 -S`.
"""

import http.client
import sys
from urllib.parse import urlsplit


def post(hosts_file, url, limit, headers):
    hosts = {}
    with open(hosts_file) as f:
        for line in f:
            host, ip, port = line.split()
            hosts[host] = ip, int(port)
    parts = urlsplit(url)
    if parts.scheme == "http" and parts.hostname in hosts:
        ip, port = hosts[parts.hostname]
    elif parts.hostname == "127.0.0.1":
        ip, port = "127.0.0.1", parts.port
    else:
        return "No answer"
    conn = http.client.HTTPConnection(ip, port, timeout=limit)
    try:
        conn.request("POST", parts.path, body=b"", headers=headers)
        text = conn.getresponse().read().decode()
        return text if text in ("Success", "Refused") else "No answer"
    except TimeoutError:
        return "Timed out"
    except OSError:
        return "No answer"
    finally:
        conn.close()


def main(argv):
    """send.py HOSTS URL LIMIT [NUMBER NODE TARGET]"""
    hosts, url, limit = argv[:3]
    headers = {}
    if len(argv) > 3:
        number, node, target = argv[3:]
        headers = {"X-Message-Number": number, "X-Node": node, "X-Target": target, "X-Type": "ping"}
    print(post(hosts, url, float(limit), headers))


if __name__ == "__main__":
    main(sys.argv[1:])
