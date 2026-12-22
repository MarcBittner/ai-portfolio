#!/usr/bin/env python3
"""STAND-IN for the cachecheck image, used only by kind-check.sh. Not the product.

It takes the same subcommands as the manifests use and does two checks, so that the
manifests, the read-only user and the network rules are exercised for real.
"""
import argparse
import json
import os
import socket
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Redis:
    def __init__(self, addr, user, password):
        host, port = addr.rsplit(":", 1)
        self.sock = socket.create_connection((host, int(port)), timeout=5)
        self.file = self.sock.makefile("rb")
        self.call("AUTH", user, password)

    def call(self, *args):
        out = b"*%d\r\n" % len(args)
        for arg in args:
            raw = str(arg).encode()
            out += b"$%d\r\n%s\r\n" % (len(raw), raw)
        self.sock.sendall(out)
        return self.read()

    def read(self):
        line = self.file.readline().rstrip(b"\r\n")
        kind, rest = line[:1], line[1:].decode()
        if kind == b"+":
            return rest
        if kind == b"-":
            raise RuntimeError(rest)
        if kind == b":":
            return int(rest)
        if kind == b"$":
            return None if rest == "-1" else self.file.read(int(rest) + 2)[:-2].decode()
        if kind == b"*":
            return [self.read() for _ in range(int(rest))]
        raise RuntimeError(f"unexpected reply {line!r}")


def pairs(flat):
    return dict(zip(flat[::2], flat[1::2]))


def collect(args):
    redis = Redis(args.addr, args.user, os.environ[args.password_env])
    shards = []
    for entry in redis.call("CLUSTER", "SHARDS"):
        nodes = [pairs(n) for n in pairs(entry)["nodes"]]
        shards.append([{"role": n["role"], "health": n["health"], "ip": n.get("ip")} for n in nodes])
    try:
        redis.call("SET", "standin-write-probe", "1")
        refused = ""
    except RuntimeError as error:
        refused = str(error)
    info = redis.call("INFO", "server")
    version = next(l.split(":")[1] for l in info.splitlines() if l.startswith("redis_version"))
    return {"standin": True, "redis_version": version, "write_refused": refused, "shards": shards}


def review(snapshot):
    alone = [s for s in snapshot["shards"]
             if not any(n["role"] == "replica" and n["health"] == "online" for n in s)]
    return {
        "FO1": "fail" if alone or not snapshot["shards"] else "pass",
        "ACL": "pass" if snapshot["write_refused"].startswith("NOPERM") else "fail",
    }


def serve(args):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            status, body = 200, "ok\n"
            if self.path == "/metrics":
                try:
                    body = "".join(f'cachecheck_findings{{id="{i}",verdict="{v}"}} 1\n'
                                   for i, v in review(collect(args)).items())
                except (OSError, RuntimeError) as error:
                    status, body = 503, f"{error}\n"
            self.send_response(status)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(body.encode())

        def log_message(self, *a):
            pass

    host, port = args.listen.rsplit(":", 1)
    ThreadingHTTPServer((host, int(port)), Handler).serve_forever()


def main():
    parser = argparse.ArgumentParser(prog="cachecheck (stand-in)")
    parser.add_argument("command", choices=["serve", "collect", "review"])
    for flag in ("--listen", "--addr", "--tls", "--user", "--password-env", "--snapshot", "--peak", "--format", "-o"):
        parser.add_argument(flag)
    args = parser.parse_args()
    if args.command == "serve":
        serve(args)
    elif args.command == "collect":
        with open(args.o, "w") as handle:
            json.dump(collect(args), handle)
    else:
        with open(args.snapshot) as handle:
            snapshot = json.load(handle)
        findings = review(snapshot)
        print("STAND-IN review, not the product")
        print(f"redis {snapshot['redis_version']}, {len(snapshot['shards'])} shards")
        print(f"write attempt by the review user: {snapshot['write_refused'] or 'ACCEPTED'}")
        for check, verdict in findings.items():
            print(f"{check} {verdict}")
        sys.exit(1 if "fail" in findings.values() else 0)


if __name__ == "__main__":
    main()
