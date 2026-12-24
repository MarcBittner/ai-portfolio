"""Turns findings into configuration commands and finds an order that never drops a tunnel."""
import re
import time
from ipaddress import AddressValueError, IPv4Address
from urllib.parse import urlsplit

from . import commands, pki, rules
from .model import InputError, Prop
from .parse import blocks
from .tunnels import BOXES, GOOD_DH, Lab, agree_esp, agree_ike

MAX_TRIES = 600
MAX_SECONDS = 4
MAX_EDITS = 40
RANK = {"crl": 0, "offer:outer": 1, "pfs:outer": 2, "strip:outer": 3, "offer:inner": 4, "trust": 5, "enroll": 6,
        "untrust": 7, "pfs:inner": 8, "strip:inner": 9}
# The tunnels that carry the management session to a gateway at the other site.
NEEDS = {"outer": {"outer"}, "inner": {"outer", "inner"}}
CHECKS = {
    "cisco": {"crl": "show crypto pki crls", "enroll": "show crypto pki certificates",
              "mtu": "show interfaces tunnel; ping with df-bit", "black": "show ip access-lists",
              "mgmt": "show line vty 0; show ip http server status", "": "show crypto ikev2 sa detailed"},
    "junos": {"crl": "show security pki crl detail", "enroll": "show security pki local-certificate detail",
              "mtu": "show interfaces st0; ping do-not-fragment", "black": "show security zones",
              "mgmt": "show configuration system services", "": "show security ike security-associations detail"},
}


def _other(box: str) -> str:
    return ("B" if box[0] == "A" else "A") + box[1:]


class _Build:
    def __init__(self, s: dict, memo: dict):
        self.s, self.memo = s, memo
        self.lab = Lab(s, memo)
        self.edits: list[dict] = []
        self.manual: list[str] = []

    def text(self, box: str) -> str:
        return self.s["boxes"][box]["config"]

    def line(self, box: str, n: int) -> str:
        rows = self.text(box).splitlines()
        return rows[n - 1].strip() if 0 < n <= len(rows) else ""

    def free(self, box: str, name: str) -> str:
        taken = set(re.findall(r"\S+", self.text(box) + self.s["boxes"][box]["pem"]))
        while name in taken:
            name += "-N"
        return name

    def used(self, box: str, name: str) -> int:
        return len(re.findall(rf"(?<!\S){re.escape(name)}(?!\S)", self.text(box)))

    def add(self, id_: str, title: str, why: str, *changes: tuple) -> None:
        if len(self.edits) >= MAX_EDITS:
            self.manual.append(f"The plan holds {MAX_EDITS} steps at most. Apply these, then plan again for the rest")
            return
        made = []
        for box, do, undo, *pem in changes:
            try:
                commands.run(self.text(box), "\n".join(do))
            except InputError as e:
                self.manual.append(f"{title} on {self.lab.name(box)}: change this by hand ({e})")
                return
            made.append({"box": box, "host": self.lab.name(box), "commands": "\n".join(do),
                         "rollback": "\n".join(undo), "pem": pem[0] if pem else ""})
        self.edits.append({"id": id_, "title": title, "why": why, "changes": made})

    # One method per kind of repair

    def crls(self) -> None:
        for name, link in self.lab.links.items():
            for f in link.faults:
                if f.startswith("The CRL of "):
                    self.manual.append(f"{f}. Publish a new CRL at that CA and paste it under CRLs, limits and site names")
            for c in link.crls:
                if not c.strict or c.carriers == frozenset():
                    continue
                site = self.lab.sites[c.box[0] == "B"]
                host = self.lab.name(c.box)
                url = self._near_server(c)
                if not url:
                    self.manual.append(f"Set up a web server at {site} with a copy of the {name} CA's CRL and add its "
                                       f"address to the CRL server list. {host} has no copy it can reach without a tunnel")
                    continue
                label = next(lb for lb, _ in link.vpns[c.box].trust if lb in self.lab.stores[c.box].ca
                             and pki.ca_id(self.lab.stores[c.box].ca[lb]) == c.ca)
                if self.lab.boxes[c.box].vendor == "cisco":
                    issuer = pki.cn(self.lab.stores[c.box].ca[label].subject).lower()
                    m = self.free(c.box, "NEAR-CRL")
                    old = [ln for _, h, kids in blocks(self.text(c.box)) if h == f"crypto pki trustpoint {label}"
                           for _, ln in kids if " override cdp " in ln]
                    do = [f"crypto pki certificate map {m} 10", f" issuer-name co {issuer}",
                          f"crypto pki trustpoint {label}", *[f" no {x}" for x in old],
                          f" match certificate {m} override cdp url {url}"]
                    undo = [f"crypto pki trustpoint {label}", f" no match certificate {m} override cdp url {url}",
                            *[f" {x}" for x in old], f"no crypto pki certificate map {m} 10"]
                else:
                    base = f"security pki ca-profile {label} revocation-check crl url"
                    was = self.lab.boxes[c.box].trusts[label].url
                    do = [f"set {base} {url}"]
                    undo = [f"set {base} {was}" if was else f"delete {base} {url}"]
                self.add(f"crl:{name}:{c.box[0]}", "Fetch the CRL from the near copy",
                         f"{host} could get the CRL only through a tunnel that cannot start without it. "
                         "First in the order, because any reboot during the change would leave the site dark.",
                         (c.box, do, undo))

    def _near_server(self, c) -> str | None:
        """A listed server this box reaches with no tunnel, serving the same file name as today's address."""
        file = (c.url or "").rpartition("/")[2]
        for url in sorted(self.lab.servers):
            if not url.endswith("/" + file) or not file:
                continue
            try:
                path, _ = self.lab.trace(c.box, IPv4Address(urlsplit(url).hostname or ""))
            except AddressValueError:
                continue
            if path == set():
                return url
        return None

    def offers(self) -> None:
        for name, link in self.lab.links.items():
            if len(link.vpns) < 2:
                continue
            strong, weak = {}, {}
            for box, v in link.vpns.items():
                for kind, props in (("ike", v.ike), ("esp", v.esp)):
                    esp = kind == "esp"
                    weak[box, kind] = [p for p in props if rules.weak_parts(p, esp)]
                    strong[box, kind] = [p for p in props if p not in weak[box, kind] and not rules.incomplete(p, esp)]
            boxes = list(link.vpns)
            if not any(weak.values()):
                continue
            junos = any(self.lab.boxes[b].vendor == "junos" for b in boxes)
            new: dict[tuple[str, str], str] = {}
            goal: dict[str, Prop] = {}
            for kind, agree in (("ike", agree_ike), ("esp", agree_esp)):
                a, b = boxes
                if agree(strong[a, kind], strong[b, kind]):
                    continue
                # Junos releases differ on GCM for IKE, so a mixed pair settles on CBC with SHA-384.
                fits = [p for p in strong[a, kind] + strong[b, kind]
                        if kind == "esp" or not junos or "gcm" not in p.enc[0]]
                goal[kind] = fits[0] if fits else Prop(
                    "", 0, ["aes-cbc-256" if junos and kind == "ike" else "aes-gcm-256"], ["sha384"], ["sha384"], [20])
                for box in boxes:
                    if goal[kind] not in strong[box, kind]:
                        new[box, kind] = self.free(box, "APPROVED-" + kind.upper())
            for box in boxes:
                make = self._offer_cisco if self.lab.boxes[box].vendor == "cisco" else self._offer_junos
                mine = {k: n for (b, k), n in new.items() if b == box}
                if mine:
                    do, undo = make(link.vpns[box], mine, goal, box)
                    self.add(f"offer:{name}:{box[0]}", "Offer the approved suite next to the old one",
                             "Both ends must know the new suite before either may forget the old one.", (box, do, undo))
                bad = {k: weak[box, k] for k in ("ike", "esp") if weak[box, k]}
                if bad:
                    cut = self._strip_cisco if self.lab.boxes[box].vendor == "cisco" else self._strip_junos
                    keep = [p.name for p in strong[box, "esp"]] + ([mine["esp"]] if "esp" in mine else [])
                    do, undo = cut(link.vpns[box], bad, keep, mine, box)
                    self.add(f"strip:{name}:{box[0]}", "Stop offering the old suite",
                             "A gateway that still offers it can be talked down to it, even if today's tunnel is strong.",
                             (box, do, undo))

    def _offer_cisco(self, v, mine, goal, box):
        do, undo = [], []
        if "ike" in mine:
            p, n = goal["ike"], mine["ike"]
            gcm = "gcm" in p.enc[0]
            digest = f" prf {p.prf[0]}" if gcm else f" integrity {p.integ[0]}"
            do += [f"crypto ikev2 proposal {n}", f" encryption {p.enc[0]}", digest, f" group {p.dh[0]}",
                   f"crypto ikev2 policy {v.names['ike_policy']}", f" proposal {n}"]
            undo += [f"crypto ikev2 policy {v.names['ike_policy']}", f" no proposal {n}", f"no crypto ikev2 proposal {n}"]
        if "esp" in mine:
            p, n = goal["esp"], mine["esp"]
            words = "esp-gcm 256" if "gcm" in p.enc[0] else f"esp-aes 256 esp-{p.integ[0]}-hmac"
            old = " ".join(x.name for x in v.esp)
            do += [f"crypto ipsec transform-set {n} {words}", " mode tunnel",
                   f"crypto ipsec profile {v.names['esp_profile']}", f" set transform-set {n} {old}"]
            undo += [f"crypto ipsec profile {v.names['esp_profile']}", f" set transform-set {old}",
                     f"no crypto ipsec transform-set {n} {words}"]
        return do, undo

    def _offer_junos(self, v, mine, goal, box):
        do, undo = [], []
        enc = {"aes-gcm-256": "aes-256-gcm", "aes-cbc-256": "aes-256-cbc"}
        if "ike" in mine:
            p, n, pol = goal["ike"], mine["ike"], v.names["ike_policy"]
            auth = next((self.line(box, i + 1).rpartition(" ")[2] for i, ln in enumerate(self.text(box).splitlines())
                         if f"ike proposal {v.ike[0].name} authentication-method" in ln), "ecdsa-signatures-384")
            base = f"set security ike proposal {n}"
            do += [f"{base} authentication-method {auth}", f"{base} dh-group group{p.dh[0]}",
                   f"{base} authentication-algorithm sha-{(p.integ or p.prf)[0][3:]}",
                   f"{base} encryption-algorithm {enc[p.enc[0]]}", f"{base} lifetime-seconds {min(v.ike_life[0], 86400)}",
                   f"set security ike policy {pol} proposals {n}"]
            undo += [f"delete security ike policy {pol} proposals {n}", f"delete security ike proposal {n}"]
        if "esp" in mine:
            p, n, pol = goal["esp"], mine["esp"], v.names["esp_policy"]
            base = f"set security ipsec proposal {n}"
            do += [f"{base} protocol esp", f"{base} encryption-algorithm {enc[p.enc[0]]}",
                   *([] if "gcm" in p.enc[0] else [f"{base} authentication-algorithm hmac-sha-{p.integ[0][3:]}"]),
                   f"{base} lifetime-seconds {min(v.esp_life[0], self.lab.limits['esp_hours'] * 3600)}",
                   f"set security ipsec policy {pol} proposals {n}"]
            undo += [f"delete security ipsec policy {pol} proposals {n}", f"delete security ipsec proposal {n}"]
        return do, undo

    def _strip_cisco(self, v, bad, keep, mine, box):
        do, undo = [], []
        kids = {h: [ln for _, ln in k] for _, h, k in blocks(self.text(box))}
        for p in bad.get("ike", []):
            pol = f"crypto ikev2 policy {v.names['ike_policy']}"
            do += [pol, f" no proposal {p.name}"]
            undo = [pol, f" proposal {p.name}", *undo]
            if self.used(box, p.name) == 2:
                head = f"crypto ikev2 proposal {p.name}"
                do += [f"no {head}"]
                undo = [head, *[f" {ln}" for ln in kids[head]], *undo]
        if "esp" in bad:
            prof = f"crypto ipsec profile {v.names['esp_profile']}"
            old = " ".join(([mine["esp"]] if "esp" in mine else []) + [p.name for p in v.esp])
            do += [prof, f" set transform-set {' '.join(keep)}"] if keep else [prof, " no set transform-set"]
            back = []
            for p in bad["esp"]:
                if self.used(box, p.name) == 2:
                    head = self.line(box, p.line)
                    do += [f"no {head}"]
                    back += [head, *[f" {ln}" for ln in kids[head]]]
            undo = [*undo, *back, prof, f" set transform-set {old}"]
        return do, undo

    def _strip_junos(self, v, bad, keep, mine, box):
        do, undo = [], []
        for kind, layer, pol in (("ike", "ike", "ike_policy"), ("esp", "ipsec", "esp_policy")):
            for p in bad.get(kind, []):
                ref = f"security {layer} policy {v.names[pol]} proposals {p.name}"
                do.append(f"delete {ref}")
                undo.append(f"set {ref}")
                if self.used(box, f"policy {v.names[pol]} proposals {p.name}") == self.used(box, f"proposals {p.name}"):
                    base = f"security {layer} proposal {p.name}"
                    do.append(f"delete {base}")
                    undo += [ln.strip() for ln in self.text(box).splitlines() if ln.strip().startswith(f"set {base} ")]
        return do, undo

    def pfs(self) -> None:
        for name, link in self.lab.links.items():
            groups = {v.pfs for v in link.vpns.values()}
            if len(link.vpns) < 2 or (len(groups) == 1 and (None in groups or groups <= GOOD_DH)):
                continue
            changes = []
            far = "B" if self.s["seat"] == "A" else "A"
            for box in sorted(link.vpns, key=lambda b: b[0] != far):
                v = link.vpns[box]
                if v.pfs == 20:
                    continue
                if self.lab.boxes[box].vendor == "cisco":
                    head = f"crypto ipsec profile {v.names['esp_profile']}"
                    changes.append((box, [head, " set pfs group20"],
                                    [head, f" set pfs group{v.pfs}" if v.pfs else " no set pfs"]))
                else:
                    base = f"security ipsec policy {v.names['esp_policy']} perfect-forward-secrecy keys"
                    changes.append((box, [f"set {base} group20"],
                                    [f"set {base} group{v.pfs}" if v.pfs else f"delete {base}"]))
            self.add(f"pfs:{name}", "Move both ends to rekey group 20 together",
                     "This setting holds one value, so the ends cannot overlap. Change the far end first, then the near "
                     "end, both before the next rekey.", *changes)

    def cas(self) -> None:
        wrong, home = rules.wrong_layer(self.lab)
        foreign = rules.foreign_trust(self.lab)
        for box in wrong:
            name, peer = box[2:], _other(box)
            link = self.lab.links[name]
            target = home.get(name)
            host = self.lab.name(box)
            ca = next((c for st in self.lab.stores.values() for c in st.ca.values() if pki.ca_id(c) == target), None)
            if ca is None:
                self.manual.append(f"Set up a separate CA for the {name} tunnel and enroll {host} with it")
                continue
            self._trust_add(name, peer, target)
            if not pki.lab_ca_key(ca):
                self.manual.append(f"Ask the operator of {pki.cn(ca.subject)} for a certificate for {host}, then load it "
                                   "here. This tool can issue only under the two lab CAs")
                continue
            v = link.vpns[box]
            near = next((c.url for c in link.crls if c.box == box and c.ca == target), None)
            cert = pki.issue(ca, v.local_id or f"{host}.lab.example", near, self.lab.now.replace(hour=0))
            if self.lab.boxes[box].vendor == "junos":
                label = self.free(box, f"{v.cert}-2")
                base = f"set security ike policy {v.names['ike_policy']} certificate local-certificate"
                change = (box, [f"{base} {label}"], [f"{base} {v.cert}"], f"# local {label}\n{pki.pem(cert)}")
            else:
                label = self.free(box, f"{name.upper()}-CA-2")
                tp, prof = f"crypto pki trustpoint {label}", f"crypto ikev2 profile {v.names['ike_profile']}"
                was = self.line(box, v.cert_line)
                change = (box, [tp, " enrollment terminal pem", " revocation-check crl", prof, f" no {was}",
                                f" pki trustpoint {label}"],
                          [prof, f" no pki trustpoint {label}", f" {was}", f"no {tp}"],
                          f"# local {label}\n{pki.pem(cert)}# ca {label}\n{pki.pem(ca)}")
                foreign = [f for f in foreign if f[:2] != (box, v.cert)]
            self.add(f"enroll:{name}:{box[0]}", f"Load a certificate from {pki.cn(ca.subject)} and switch to it",
                     f"The peer must accept {pki.cn(ca.subject)} before it sees this certificate.", change)
        for box, label, line in foreign:
            self._trust_drop(box, label, line)

    def _trust_add(self, name: str, box: str, ca: bytes) -> None:
        v = self.lab.links[name].vpns[box]
        st = self.lab.stores[box]
        if any(lb in st.ca and pki.ca_id(st.ca[lb]) == ca for lb, _ in v.trust):
            return
        label = next((lb for lb, c in st.ca.items() if pki.ca_id(c) == ca), None)
        if not label or label not in self.lab.boxes[box].trusts:
            self.manual.append(f"Load the {name} CA certificate on {self.lab.name(box)}")
            return
        if self.lab.boxes[box].vendor == "cisco":
            head, ln = f"crypto ikev2 profile {v.names['ike_profile']}", f"pki trustpoint {label}"
            do, undo = [head, f" {ln} verify"], [head, f" no {ln} verify"]
        elif v.names["trust_kind"] == "trusted-ca-group":
            ln = f"security pki trusted-ca-group {v.names['trust_ref']} ca-profiles {label}"
            do, undo = [f"set {ln}"], [f"delete {ln}"]
        else:
            group = self.free(box, "BOTH-CAS")
            base = f"security ike policy {v.names['ike_policy']} certificate trusted-ca"
            old = f"{base} ca-profile {v.names['trust_ref']}"
            do = [f"set security pki trusted-ca-group {group} ca-profiles {x}" for x in (v.names["trust_ref"], label)]
            do += [f"delete {old}", f"set {base} trusted-ca-group {group}"]
            undo = [f"delete {base} trusted-ca-group {group}", f"set {old}",
                    f"delete security pki trusted-ca-group {group}"]
        self.add(f"trust:{name}:{box[0]}", f"Also accept {pki.cn(st.ca[label].subject)}",
                 "Trust comes before certificates. The old CA stays accepted until the peer has switched.",
                 (box, do, undo))

    def _trust_drop(self, box: str, label: str, line: int) -> None:
        v = self.lab.links[box[2:]].vpns[box]
        if self.lab.boxes[box].vendor == "cisco":
            head, was = f"crypto ikev2 profile {v.names['ike_profile']}", self.line(box, line)
            do, undo = [head, f" no {was}"], [head, f" {was}"]
        elif v.names["trust_kind"] == "trusted-ca-group":
            ln = f"security pki trusted-ca-group {v.names['trust_ref']} ca-profiles {label}"
            do, undo = [f"delete {ln}"], [f"set {ln}"]
        elif v.names["trust_kind"] == "all":
            group = self.free(box, box[2:].upper() + "-ONLY")
            base = f"security ike policy {v.names['ike_policy']} certificate trusted-ca trusted-ca-group {group}"
            keep = [x for x, _ in v.trust if x != label]
            do = [*[f"set security pki trusted-ca-group {group} ca-profiles {x}" for x in keep], f"set {base}"]
            undo = [f"delete {base}", f"delete security pki trusted-ca-group {group}"]
        else:
            return
        self.add(f"untrust:{box[2:]}:{box[0]}", f"Stop accepting {pki.cn(self.lab.stores[box].ca[label].subject)}",
                 "Only safe once the peer no longer shows a certificate from it.", (box, do, undo))

    def settings(self) -> None:
        found = {r["id"]: r["findings"] for r in rules.check(self.lab)}
        lab = self.lab
        for name, link in lab.links.items():
            for box, v in link.vpns.items():
                self._lifetimes(name, box, v)
                bad = [f for f in found["mtu"] if f["box"] == box and f["status"] == "fail"]
                if not bad:
                    continue
                carrier = lab.links["outer"].vpns.get(box[0] + "-outer")
                room = lab.limits["black_mtu"] if name == "outer" else carrier.mtu
                fit = rules.best_inside(lab, name, room, name == "outer" and lab.limits["nat"])
                if lab.boxes[box].vendor == "cisco":
                    head = f"interface {v.names['tunnel']}"
                    change = (box, [head, f" ip mtu {fit}"], [head, f" ip mtu {v.mtu}"])
                else:
                    unit = "set interfaces {} unit {} family inet mtu".format(*v.iface.split("."))
                    change = (box, [f"{unit} {fit}"], [f"{unit} {v.mtu}"])
                self.add(f"mtu:{name}:{box[0]}", f"Lower the {name} tunnel MTU to {fit}",
                         "Leaves room for the encryption of both layers.", change)
        for box in BOXES:
            black = [f for f in found["black"] if f["box"] == box and f["status"] == "fail" and "permit" in f["text"]]
            for i, f in enumerate(black):
                self._acl_drop(box, f["line"], i)
            answers = [f for f in found["black"] if f["box"] == box and "answers" in f["text"]]
            for i, f in enumerate(answers):
                was = self.line(box, f["line"])
                self.add(f"black:{box[2:]}:{box[0]}" + (f":{i}" if i else ""), "Close the Black side to all but IKE",
                         "Nothing else may answer there.", (box, [was.replace("set ", "delete ", 1)], [was]))
            for i, (text, line) in enumerate(lab.boxes[box].clear_mgmt):
                self._clear_text(box, text, line, i)

    def _lifetimes(self, name: str, box: str, v) -> None:
        cisco = self.lab.boxes[box].vendor == "cisco"
        for kind, props, (sec, line), hours in (("ike", v.ike, v.ike_life, self.lab.limits["ike_hours"]),
                                                ("esp", v.esp, v.esp_life, self.lab.limits["esp_hours"])):
            top = hours * 3600
            if sec <= top:
                continue
            was = self.line(box, line)
            if cisco:
                head = (f"crypto ikev2 profile {v.names['ike_profile']}" if kind == "ike"
                        else f"crypto ipsec profile {v.names['esp_profile']}")
                key = "lifetime" if kind == "ike" else "set security-association lifetime seconds"
                do = [head, f" {key} {top}"]
                undo = [head, f" {was}" if was.startswith(key) else f" no {key} {top}"]
            else:
                layer = "ike" if kind == "ike" else "ipsec"
                # A weak proposal is removed as a whole, and its replacement already has a short lifetime.
                long = [p for p in props if (p.life or (0, 0))[0] > top and not rules.weak_parts(p, kind == "esp")]
                if not long:
                    continue
                do = [f"set security {layer} proposal {p.name} lifetime-seconds {top}" for p in long]
                undo = [self.line(box, p.life[1]) for p in long]
            self.add(f"life-{kind}:{name}:{box[0]}", f"Limit {kind.upper()} keys to {hours} hours",
                     "Each end keeps its own clock, so this can be changed on one end at a time.", (box, do, undo))

    def _acl_drop(self, box: str, line: int, i: int) -> None:
        for _, head, kids in blocks(self.text(box)):
            at = next((j for j, (n, _) in enumerate(kids) if n == line), None)
            if at is None:
                continue
            seq = 0
            for _, ln in kids[:at + 1]:
                m = re.match(r"(\d+) ", ln)
                seq = int(m[1]) if m else seq + 10
            entry = re.sub(r"^\d+ ", "", kids[at][1])
            self.add(f"black:{box[2:]}:{box[0]}" + (f":{i}" if i else ""), "Close the Black side to all but IKE and ESP",
                     "The outer gateway is managed from the Gray side.",
                     (box, [head, f" no {entry}"], [head, f" {seq} {entry}"]))

    def _clear_text(self, box: str, text: str, line: int, i: int) -> None:
        if text.startswith("set "):
            change = (box, [text.replace("set ", "delete ", 1)], [text])
        elif text == "ip http server":
            change = (box, [f"no {text}"], [text])
        else:
            head = next(h for _, h, kids in blocks(self.text(box)) if any(n == line for n, _ in kids))
            change = (box, [head, " transport input ssh"], [head, f" {text}"])
        self.add(f"mgmt:{box[2:]}:{box[0]}" + (f":{i}" if i else ""), "Turn off clear-text management",
                 "Check that you hold an SSH session before you apply it.", change)

    def revocation(self) -> None:
        for name, link in self.lab.links.items():
            for box, v in link.vpns.items():
                for label, _ in v.trust:
                    t = self.lab.boxes[box].trusts.get(label)
                    if not t or t.mode == "strict":
                        continue
                    was = self.line(box, t.line)
                    if self.lab.boxes[box].vendor == "cisco":
                        head = f"crypto pki trustpoint {label}"
                        change = (box, [head, " revocation-check crl"],
                                  [head, f" {was}" if was.startswith("revocation") else " no revocation-check"])
                    else:
                        change = (box, [was.replace("set ", "delete ", 1)], [was])
                    self.add(f"revoke:{name}:{box[0]}:{label}", f"Enforce the revocation check for {label}",
                             "Safe only where the CRL can be fetched today.", change)


def _rank(edit: dict, near: str) -> tuple:
    kind, _, rest = edit["id"].partition(":")
    layer = rest.split(":")[0]
    r = RANK.get(kind, RANK.get(f"{kind}:{layer}", 10))
    return r, layer != "outer", edit["changes"][0]["box"][0] == near


def _apply(s: dict, edit: dict) -> dict:
    out = {**s, "boxes": {k: dict(v) for k, v in s["boxes"].items()}}
    for c in edit["changes"]:
        b = out["boxes"][c["box"]]
        b["config"] = commands.run(b["config"], c["commands"])
        b["pem"] += c["pem"]
    return out


def _no_way_in(edit: dict, up: frozenset, seat: str) -> list[dict]:
    """The far boxes of this step that cannot be managed from here, because the tunnels to them are down."""
    return [c for c in edit["changes"] if c["box"][0] != seat and not NEEDS[c["box"][2:]] <= up]


class _Position:
    """The four boxes after some steps, with the tunnels and stored CRLs carried along."""

    def __init__(self, s: dict, memo: dict, before: "_Position | None" = None):
        self.s, self.memo, self.lab = s, memo, Lab(s, memo)
        self.up, self.cache = (self.lab.settle(before.up, before.cache) if before else self.lab.running_state())

    def after(self, edit: dict) -> "_Position":
        return _Position(_apply(self.s, edit), self.memo, self)


def _search(start: _Position, edits: list[dict]) -> list[dict]:
    """Depth first, best-ranked step first. A step is allowed only if no working tunnel drops."""
    best: list[dict] = []
    seen: set[frozenset] = set()
    tries, deadline = 0, time.monotonic() + MAX_SECONDS

    def go(pos: _Position, done: list[dict]) -> bool:
        nonlocal best, tries
        if len(done) > len(best):
            best = list(done)
        if len(done) == len(edits):
            return True
        for e in edits:
            key = frozenset(x["id"] for x in done) | {e["id"]}
            if e in done or key in seen or tries >= MAX_TRIES or time.monotonic() > deadline:
                continue
            seen.add(key)
            if _no_way_in(e, pos.up, pos.s["seat"]):
                seen.discard(key)
                continue
            tries += 1
            try:
                nxt = pos.after(e)
            except InputError:
                continue
            if pos.up <= nxt.up and go(nxt, [*done, e]):
                return True
        return False

    go(start, [])
    return best


def _edits(s: dict, memo: dict) -> _Build:
    b = _Build(s, memo)
    b.crls()
    b.offers()
    b.pfs()
    b.cas()
    b.revocation()
    b.settings()
    return b


def build(s: dict, memo: dict | None = None) -> dict:
    memo = {} if memo is None else memo
    b = _edits(s, memo)
    near = s["seat"]
    ranked = sorted(b.edits, key=lambda e: _rank(e, near))
    safe = _search(_Position(s, memo), ranked)
    chosen = {e["id"] for e in safe}
    end = _Position(s, memo)
    for e in safe:
        end = end.after(e)
    left = []
    for e in ranked:
        if e["id"] in chosen:
            continue
        try:
            broken = end.after(e)
            why = ("; ".join(f for t in end.up - broken.up for f in broken.lab.links[t].faults)
                   or "No safe place was found in the time allowed")
        except InputError as err:
            why = str(err)
        if _no_way_in(e, end.up, near):
            why = "The tunnel to this gateway is down, so it can only be done on site"
        left.append({"id": e["id"], "title": e["title"], "host": e["changes"][0]["host"], "why": why})
    order = {"near": [near + "-outer", near + "-inner", _other(near + "-outer"), _other(near + "-inner")]}
    order["far"] = order["near"][2:] + order["near"][:2]
    boxwise = {k: [e["id"] for box in v for e in b.edits if e["changes"][0]["box"] == box] for k, v in order.items()}
    return {"edits": b.edits, "manual": list(dict.fromkeys(b.manual)), "left_out": left,
            "orders": {"safe": [e["id"] for e in safe], **boxwise}}


def walk(s: dict, order: list[str], memo: dict | None = None) -> dict:
    """Plays an order step by step and stops at the first one that drops a tunnel."""
    memo = {} if memo is None else memo
    known = {e["id"]: e for e in _edits(s, memo).edits}
    if len(set(order)) != len(order) or not set(order) <= set(known):
        raise InputError("The order names a step that is not in the plan, or names one twice")
    pos = _Position(s, memo)
    steps, stopped = [], len(order)
    for i, id_ in enumerate(order):
        e = known[id_]
        lost = _no_way_in(e, pos.up, s["seat"])
        row = {"id": id_, "title": e["title"], "why": e["why"], "travel": bool(lost), "faults": [], "changes": [
            {k: c[k] for k in ("box", "host", "commands", "rollback")} | {
                "loads_certificate": bool(c["pem"]), "far": c["box"][0] != s["seat"],
                "check": _check(pos.lab.boxes[c["box"]].vendor, id_)} for c in e["changes"]]}
        if lost:
            row |= {"outcome": "no way in", "tunnels": pos.lab.as_dict(pos.up)}
        else:
            nxt = pos.after(e)
            dropped = pos.up - nxt.up
            far = [c for c in e["changes"] if c["box"][0] != s["seat"] and NEEDS[c["box"][2:]] & dropped]
            found = rules.check(nxt.lab)
            row |= {"outcome": "drop" if dropped else "ok", "tunnels": nxt.lab.as_dict(nxt.up), "travel": bool(far),
                    "faults": [f for t in sorted(dropped, reverse=True) for f in nxt.lab.links[t].faults],
                    "suite": {t: link.ike for t, link in nxt.lab.links.items()},
                    "open": sum(r["status"] == "fail" for r in found),
                    "cold": {x: all(nxt.lab.cold(x)[0].values()) for x in "AB"}}
            pos = nxt
        steps.append(row)
        if row["outcome"] != "ok":
            stopped = i + 1
            break
    return {"steps": steps, "not_reached": order[stopped:], "result": pos.s}


def _check(vendor: str, id_: str) -> str:
    kinds = CHECKS[vendor]
    return kinds.get(id_.split(":")[0], kinds[""])
