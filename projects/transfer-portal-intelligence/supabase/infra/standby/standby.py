#!/usr/bin/env python3
"""Second copy of this demo on another machine, and the switch between the two.

  standby.py cloud     create the standby tunnel, its routes and DNS name; writes the connector token to $TUNNEL_ENV
  standby.py watch     run forever: point HOST at the standby after 3 failed page checks, point it back after 3 good ones
  standby.py status    print which copy HOST points at and whether each copy serves the page

The public name normally matches the zone's wildcard record, which leads to the primary tunnel. A record of its own overrides
the wildcard, so "fail over" is creating that record and "fail back" is deleting it. Needs CF_TOKEN (tunnel edit, DNS edit).
"""
import http.cookiejar
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.cloudflare.com/client/v4"
ZONE = "tanglement.dev"
SLUG = "transfer-portal-intelligence"
HOST = f"{SLUG}-demo.{ZONE}"
PRIMARY_HOST = f"{SLUG}-primary-demo.{ZONE}"
STANDBY_HOST = f"{SLUG}-standby-demo.{ZONE}"
PRIMARY_TUNNEL = "209cb6a7-1657-4d35-b47b-14832bf757a9"
STANDBY_NAME = "transfer-portal-standby"
APP = "http://tpi-sb-app:8080"
MARK = b"Advance one day"
FAILS = PASSES = 3
INTERVAL = float(os.environ.get("INTERVAL", "15"))
UA = {"User-Agent": "Mozilla/5.0 (demo-standby)"}


class Cloud:
    def __init__(self, token):
        self.token = token
        zone = self.call("GET", f"/zones?name={ZONE}")[0]
        self.zone, self.acct = zone["id"], zone["account"]["id"]

    def call(self, method, path, body=None):
        req = urllib.request.Request(API + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Authorization": "Bearer " + self.token, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.load(r)["result"]
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"{method} {path.split('?')[0]}: HTTP {e.code} {e.read()[:200].decode(errors='replace')}") from None

    def tunnel(self):
        t = self.call("GET", f"/accounts/{self.acct}/cfd_tunnel?is_deleted=false&name={STANDBY_NAME}")
        return t[0]["id"] if t else None

    def records(self, name):
        return self.call("GET", f"/zones/{self.zone}/dns_records?name={name}")

    def ingress(self, tunnel):
        return self.call("GET", f"/accounts/{self.acct}/cfd_tunnel/{tunnel}/configurations")["config"]

    def put_ingress(self, tunnel, conf):
        self.call("PUT", f"/accounts/{self.acct}/cfd_tunnel/{tunnel}/configurations", {"config": conf})

    def point(self, name, tunnel):
        body = {"type": "CNAME", "name": name, "content": f"{tunnel}.cfargotunnel.com", "proxied": True}
        have = self.records(name)
        if not have:
            self.call("POST", f"/zones/{self.zone}/dns_records", body)
        elif have[0]["content"] != body["content"]:
            raise RuntimeError(f"{name} already points at {have[0]['content']}")

    # The four calls the watcher makes.
    def on_standby(self):
        have = self.records(HOST)
        return bool(have) and have[0]["content"] == f"{self.tunnel()}.cfargotunnel.com"

    def fail_over(self):
        self.point(HOST, self.tunnel())

    def fail_back(self):
        want = f"{self.tunnel()}.cfargotunnel.com"
        for r in self.records(HOST):
            if r["content"] == want:
                self.call("DELETE", f"/zones/{self.zone}/dns_records/{r['id']}")

    def primary_routed(self):
        """The public name must still lead to the primary app, or going back would only fail again."""
        s = {r.get("hostname"): r["service"] for r in self.ingress(PRIMARY_TUNNEL)["ingress"]}
        return HOST in s and s[HOST] == s.get(PRIMARY_HOST)


class Pages:
    """Checks the front page, which needs the app, its sign-in and its database. Cookies are kept so a check is one visitor, not many."""

    def __init__(self):
        self.jars = {}

    def ok(self, host):
        jar = self.jars.setdefault(host, http.cookiejar.CookieJar())
        op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
        try:
            with op.open(urllib.request.Request(f"https://{host}/", headers=UA), timeout=12) as r:
                return r.status == 200 and MARK in r.read()
        except (OSError, ValueError):
            return False


class Watcher:
    def __init__(self, cloud, pages, log=print):
        self.cloud, self.pages, self.log = cloud, pages, log
        self.standby, self.streak, self.age = cloud.on_standby(), 0, 0

    def step(self):
        self.age += 1
        if self.age % 40 == 0:
            now = self.cloud.on_standby()
            if now != self.standby:
                self.standby, self.streak = now, 0
        if not self.standby:
            self.streak = 0 if self.pages.ok(HOST) else self.streak + 1
            if self.streak < FAILS:
                return
            if not self.pages.ok(STANDBY_HOST):
                self.log(f"primary failed {self.streak} checks, standby is not serving either: no change")
                return
            self.cloud.fail_over()
            self.standby, self.streak = True, 0
            self.log("switched to the standby copy")
        else:
            self.streak = self.streak + 1 if self.pages.ok(PRIMARY_HOST) else 0
            if self.streak < PASSES or not self.cloud.primary_routed():
                return
            self.cloud.fail_back()
            self.standby, self.streak = False, 0
            self.log("switched back to the primary copy")


def setup(cloud):
    tid = cloud.tunnel() or cloud.call("POST", f"/accounts/{cloud.acct}/cfd_tunnel", {"name": STANDBY_NAME, "config_src": "cloudflare"})["id"]
    cloud.put_ingress(tid, {"ingress": [{"hostname": h, "service": APP} for h in (HOST, STANDBY_HOST)] + [{"service": "http_status:404"}]})
    cloud.point(STANDBY_HOST, tid)
    for _ in range(6):
        conf = cloud.ingress(PRIMARY_TUNNEL)
        s = {r.get("hostname"): r["service"] for r in conf["ingress"]}
        if s.get(PRIMARY_HOST) == s[HOST]:
            break
        rules = [r for r in conf["ingress"] if r.get("hostname") and r["hostname"] != PRIMARY_HOST]
        tail = [r for r in conf["ingress"] if not r.get("hostname")]
        conf["ingress"] = rules + [{"hostname": PRIMARY_HOST, "service": s[HOST]}] + tail
        cloud.put_ingress(PRIMARY_TUNNEL, conf)
        time.sleep(3)
    else:
        raise RuntimeError("the primary check route did not hold")
    token = cloud.call("GET", f"/accounts/{cloud.acct}/cfd_tunnel/{tid}/token")
    fd = os.open(os.environ["TUNNEL_ENV"], os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(f"TUNNEL_TOKEN={token}\n")
    print("standby tunnel", tid)


def main(cmd):
    cloud = None
    while cloud is None:
        try:
            cloud = Cloud(os.environ["CF_TOKEN"])
            w = Watcher(cloud, Pages(), log=lambda m: print(m, flush=True)) if cmd == "watch" else None
        except (OSError, RuntimeError) as e:
            if cmd != "watch":
                raise
            cloud = None
            print("waiting for the network:", e, flush=True)
            time.sleep(INTERVAL)
    if cmd == "cloud":
        setup(cloud)
    elif cmd == "status":
        p = Pages()
        print(json.dumps({"serving": "standby" if cloud.on_standby() else "primary", **{h: p.ok(h) for h in (HOST, PRIMARY_HOST, STANDBY_HOST)}}))
    else:
        print("watching; now on the", "standby" if w.standby else "primary", flush=True)
        while True:
            try:
                w.step()
            except (OSError, RuntimeError, ValueError, KeyError) as e:
                print("check error:", e, flush=True)
            time.sleep(INTERVAL)


if __name__ == "__main__":
    if sys.argv[1:] not in (["cloud"], ["watch"], ["status"]):
        sys.exit(__doc__)
    main(sys.argv[1])
