"""Applies typed configuration commands to a config text, the way the box would merge them."""
import re

from .model import InputError
from .parse import detect, expand

# A child line with one of these keywords replaces the earlier one. All others add a line.
IOS_SINGLE = re.compile(
    r"(encryption|integrity|prf|group|lifetime|revocation-check|transport input|identity local|"
    r"authentication (local|remote)|set pfs|set transform-set|set ikev2-profile|"
    r"set security-association lifetime seconds|ip mtu|ip tcp adjust-mss|ip address|ip access-group|mode|"
    r"tunnel (source|destination|protection)|description)\b")
IOS_SECTION = re.compile(
    r"(crypto (pki|ikev2|ipsec (transform-set|profile))|interface|ip access-list|line|router|class-map|policy-map) ?")
IOS_GLOBAL = re.compile(r"(hostname|ip route|ip host|ip http|crypto ipsec security-association|crypto key|username|ntp) ?")
JUNOS_SINGLE = re.compile(
    r"(authentication-method|dh-group|encryption-algorithm|authentication-algorithm|lifetime-seconds|"
    r"local-certificate|trusted-ca (ca-profile|trusted-ca-group)|keys|mtu|crl url|version|bind-interface|ike-policy|"
    r"host-name|external-interface|ipsec-policy|next-hop|(local|remote)-identity \S+)$")
SKIP = ("", "!", "exit", "end", "configure terminal", "conf t", "configure", "commit", "write memory", "wr")


def run(text: str, commands: str) -> str:
    return (_ios if detect(text) == "cisco" else _junos)(text, commands)


def _key(pattern: re.Pattern, line: str) -> str | None:
    m = pattern.match(line)
    return m[0] if m else None


def _ios(text: str, commands: str) -> str:
    lines = [ln.rstrip() for ln in text.splitlines()]
    section: str | None = None

    def find(head: str) -> int | None:
        return next((i for i, ln in enumerate(lines) if ln == head), None)

    def end_of(i: int) -> int:
        j = i + 1
        while j < len(lines) and lines[j].startswith(" "):
            j += 1
        return j

    def drop(match: list[int], cmd: str) -> None:
        if not match:
            raise InputError(f"'{cmd}': there is no such line to remove")
        for i in reversed(match):
            del lines[i:end_of(i) if not lines[i].startswith(" ") else i + 1]

    for raw in commands.splitlines():
        cmd = " ".join(raw.split())
        if cmd in SKIP or cmd.startswith("!"):
            continue
        negated = cmd.startswith("no ")
        body = cmd[3:] if negated else cmd
        top = not raw.startswith(" ") and (IOS_SECTION.match(body) or IOS_GLOBAL.match(body))
        if section and re.match(r"crypto map|ip access-group", body):
            top = False
        if top and negated:
            section = None
            drop([i for i, ln in enumerate(lines) if ln == body or ln.startswith(body + " ")], cmd)
        elif top:
            opens = bool(IOS_SECTION.match(cmd)) and not IOS_GLOBAL.match(cmd)
            section = cmd if opens else None
            if find(cmd) is None:
                stem = " ".join(cmd.split()[:4]) if cmd.startswith("crypto ipsec transform-set ") else cmd
                if cmd.startswith("hostname "):
                    stem = "hostname"
                old = next((i for i, ln in enumerate(lines) if stem != cmd and ln.startswith(stem + " ")), None)
                if old is not None:
                    lines[old] = cmd
                else:
                    at = len(lines) - 1 if lines and lines[-1] == "end" else len(lines)
                    lines.insert(at, cmd)
        else:
            if section is None:
                raise InputError(f"'{cmd[:80]}': name the section first, for example: interface Tunnel10")
            i = find(section)
            kids = range(i + 1, end_of(i))
            plain = {j: re.sub(r"^\d+ (?=permit|deny|remark)", "", lines[j].strip()) for j in kids}
            if negated:
                exact = [j for j in kids if body in (plain[j], lines[j].strip())]
                if exact and section.startswith("ip access-list "):
                    # The box keeps the numbers of the entries that stay, so a rollback can find the gap.
                    lines[i + 1:end_of(i)] = [f" {n} {ln}" for n, ln in _numbered(lines, kids)]
                drop(exact or [j for j in kids if plain[j].startswith(body + " ")], cmd)
                continue
            seq = re.match(r"(\d+) (permit|deny) ", cmd)
            if seq:
                _insert_ace(lines, list(kids), int(seq[1]), cmd, i + 1)
                continue
            if cmd in plain.values():
                continue
            key = _key(IOS_SINGLE, cmd)
            old = next((j for j in kids if key and _key(IOS_SINGLE, plain[j]) == key), None)
            if old is not None:
                lines[old] = " " + cmd
            else:
                lines.insert(end_of(i), " " + cmd)
    return "\n".join(lines) + "\n"


def _numbered(lines: list[str], kids) -> list[tuple[int, str]]:
    """ACL entries with their sequence numbers. Entries shown without numbers count 10, 20, 30."""
    entries, last = [], 0
    for j in kids:
        m = re.match(r" *(\d+) (.*)", lines[j])
        last = int(m[1]) if m else last + 10
        entries.append((last, m[2] if m else lines[j].strip()))
    return entries


def _insert_ace(lines: list[str], kids: list[int], seq: int, cmd: str, at: int) -> None:
    entries = _numbered(lines, kids)
    if any(s == seq for s, _ in entries):
        raise InputError(f"'{cmd[:80]}': sequence number {seq} is taken")
    entries.append((seq, cmd.partition(" ")[2]))
    lines[at:at + len(kids)] = [f" {n} {ln}" for n, ln in sorted(entries)]


def _junos(text: str, commands: str) -> str:
    lines = [part for ln in text.splitlines() for part in expand(ln)]
    for raw in commands.splitlines():
        for cmd in expand(" ".join(raw.split())):
            if cmd in SKIP or cmd.startswith("#"):
                continue
            verb, _, path = cmd.partition(" ")
            if verb == "delete" and path:
                keep = [ln for ln in lines if ln != "set " + path and not ln.startswith(f"set {path} ")]
                if len(keep) == len(lines):
                    raise InputError(f"'{cmd[:80]}': there is no such statement to delete")
                lines = keep
            elif verb == "set" and path:
                if cmd in lines:
                    continue
                stem = cmd.rpartition(" ")[0]
                single = JUNOS_SINGLE.search(stem)
                old = next((i for i, ln in enumerate(lines) if single and ln.rpartition(" ")[0] == stem), None)
                if old is not None:
                    lines[old] = cmd
                else:
                    lines.append(cmd)
            else:
                raise InputError(f"'{cmd[:80]}': Junos commands start with set or delete")
    return "\n".join(lines) + "\n"
