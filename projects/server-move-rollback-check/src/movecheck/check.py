"""Put the files next to each other: what will break, when would anybody notice, and is there still a way back?"""

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from ipaddress import ip_address

from pydantic import BaseModel

from . import clock, fixes, scan
from .errors import InputError
from .firewall import Flow, is_private, read_groups
from .fixes import Fix, when
from .schedule import first_run
from .sheet import Sheet, read_sheet

MOST = 3000
FILE_NAMES = ("sheet", "connections", "webconfig", "hosts", "tasks", "scripts", "plan")
STATEFUL = re.compile(
    r"^azurerm_(.*public_ip|nat_gateway|managed_disk|storage_\w+|mssql_\w+|mysql_\w+|postgresql_\w+|cosmosdb_\w+|"
    r"key_vault\w*|\w*virtual_machine|virtual_network\w*|subnet|recovery_services_vault|backup_\w+|dns_\w+|"
    r"private_dns_\w+|private_endpoint|user_assigned_identity|log_analytics_workspace|service_plan|\w+_web_app)$")
SCRIPT = re.compile(r'"([^"]+\.(?:cmd|bat|ps1|vbs|js|wsf|py|exe))"|([^\s"]+\.(?:cmd|bat|ps1|vbs|js|wsf|py|exe))(?![\w.])',
                    re.I)
TOOLS = {"powershell.exe", "pwsh.exe", "cmd.exe", "cscript.exe", "wscript.exe", "robocopy.exe", "sqlcmd.exe", "bcp.exe"}


class Evidence(BaseModel):
    file: str
    line: int
    text: str


class Finding(BaseModel):
    id: str
    level: str
    title: str
    why: str
    found_out: str
    late: bool = False
    evidence: list[Evidence] = []
    advice: str = ""
    fix: Fix | None = None


class Connection(BaseModel):
    direction: str
    name: str
    address: str
    port: int | None
    documented: bool
    status: str
    note: str
    evidence: list[Evidence]
    evidence_count: int


class Result(BaseModel):
    application: str
    old_name: str
    verdict: str
    late: int
    findings: list[Finding]
    connections: list[Connection]
    clock: clock.Clock
    start: datetime
    smoke_script: str


@dataclass
class Need:
    """One place the application calls."""

    address: object | None
    port: int | None
    names: set = field(default_factory=set)
    evidence: list = field(default_factory=list)
    tasks: list = field(default_factory=list)
    kinds: set = field(default_factory=set)

    @property
    def label(self):
        return min(self.names) if self.names else str(self.address)

    @property
    def place(self):
        return f"{self.label} port {self.port}" if self.port else self.label


def _read(name, function, text):
    try:
        return function(text)
    except InputError as error:
        error.file = name
        raise


def _read_plan(text):
    if not text.strip():
        raise InputError("No plan. Paste the output of terraform show -json.")
    try:
        plan = json.loads(text)
    except RecursionError:
        raise InputError("Not a Terraform plan: nested too deep.") from None
    except ValueError as error:
        raise InputError(f"Not valid JSON: {getattr(error, 'msg', 'unreadable')}.", getattr(error, "lineno", None)) from None
    changes = plan.get("resource_changes") if isinstance(plan, dict) else None
    if not isinstance(changes, list):
        raise InputError('This JSON has no "resource_changes". Use terraform show -json with a saved plan file.')
    for change in changes:
        inner = change.get("change") if isinstance(change, dict) else None
        if not isinstance(inner, dict) or not isinstance(inner.get("actions"), list):
            raise InputError('An entry of "resource_changes" has no "change" with "actions".')
        for side in ("before", "after"):
            if not isinstance(inner.get(side) or {}, dict):
                raise InputError(f'An entry of "resource_changes" has a "{side}" that is not an object.')
    return changes


def analyse(files: dict) -> Result:
    sheet = _read("sheet", read_sheet, files["sheet"])
    changes = _read("plan", _read_plan, files["plan"])
    try:
        groups = read_groups(changes)
    except (TypeError, AttributeError):
        raise InputError("A security rule in this plan is not in the form Terraform writes.", file="plan") from None
    wanted = sheet.new_server.security_groups
    if wanted is not None:
        missing = [g for g in wanted if g not in groups]
        if missing:
            raise InputError(f"security_groups: {missing[0][:80]!r} is not in the plan. The plan has "
                             f"{', '.join(list(groups)[:5]) or 'none'}.", file="sheet")
        groups = {name: groups[name] for name in wanted}
    return _Move(files, sheet, changes, groups).result()


class _Move:
    def __init__(self, files, sheet: Sheet, changes, groups):
        self.files, self.sheet, self.changes, self.groups = files, sheet, changes, groups
        self.old, self.new = ip_address(str(sheet.old_server.address)), ip_address(str(sheet.new_server.address))
        self.reaches = sheet.reachable()
        self.dns = {n: ip_address(str(a)) for n, a in sheet.company_dns.items()}
        self.new_hosts = {n: ip_address(str(a)) for n, a in sheet.new_server.hosts.items()}
        self.moving = {n.lower() for n in sheet.new_server.takes_over}
        self.hosts = _read("hosts", scan.read_hosts, files["hosts"])
        self.seen = _read("connections", scan.read_connections, files["connections"])
        self.config, self.encrypted = _read("webconfig", scan.read_webconfig, files["webconfig"])
        self.tasks = _read("tasks", scan.read_tasks, files["tasks"])
        self.scripts = _read("scripts", scan.read_scripts, files["scripts"])
        window = sheet.window
        self.length = int((window.end - window.start).total_seconds() // 60)
        self.clock = clock.run(sheet.steps, self.length)
        last = self.clock.decision or self.clock.steps[-1]
        self.decided = window.start + timedelta(minutes=last.end)
        self.needs: dict = {}
        self.local, self.unread, self.findings = [], [], []
        self.status: dict = {}

    def at(self, minute: int) -> str:
        return f"{self.sheet.window.start + timedelta(minutes=minute):%H:%M}"

    # What the old server needs

    def _old_address(self, host: str):
        try:
            return ip_address(host)
        except ValueError:
            pass
        if host in self.hosts:
            return self.hosts[host][0]
        if host.split(".")[0] == self.sheet.old_server.name.lower():
            return self.old
        return self.dns.get(host)

    def _need(self, ref: scan.Ref, evidence, kind: str, task=None):
        if ref.host == "localhost":
            self.local.append((ref, evidence))
            return
        if ref.host in self.moving:
            return
        address = self._old_address(ref.host)
        if address == self.new or (address is not None and address.is_loopback):
            return
        need = self.needs.setdefault((address or ref.host, ref.port), Need(address, ref.port))
        if str(address) != ref.host:
            need.names.add(ref.host)
        need.evidence += [e for e in evidence if e not in need.evidence]
        need.kinds.add(kind)
        if task and task not in need.tasks:
            need.tasks.append(task)

    def collect(self):
        if len(self.seen.outbound) > MOST:
            raise InputError(f"More than {MOST} different connections out. Paste the output of one server.",
                             file="connections")
        for (address, port), evidence in self.seen.outbound.items():
            self._need(scan.Ref(str(address), port), evidence, "connections")
        for ref in self.config:
            self._need(ref, [ref.evidence], "webconfig")
        used = set()
        for task in self.tasks:
            for ref in scan.find_refs(task.command):
                self._need(ref, [task.evidence], "tasks", task)
            for match in SCRIPT.finditer(task.command):
                path = (match[1] or match[2]).lower()
                base = path.rsplit("\\", 1)[-1]
                if base in TOOLS or path.startswith(("c:\\windows\\", "%windir%", "%systemroot%")):
                    continue
                key = next((k for k in self.scripts if k == path or ("\\" not in path and k.endswith("\\" + path))), None)
                if key is None:
                    self.unread.append((match[1] or match[2], task))
                    continue
                used.add(key)
                for ref in self.scripts[key]:
                    self._need(ref, [ref.evidence, task.evidence], "tasks", task)
        for key, refs in self.scripts.items():
            for ref in refs if key not in used else []:
                self._need(ref, [ref.evidence], "scripts")

    # When would anybody notice?

    def _covered(self, need: Need, by_address=False) -> bool:
        return any(
            c.port == need.port and (c.host in need.names or c.host == str(need.address))
            and (str(c.address) == str(need.address) if c.address or by_address else True)
            for c in self.sheet.smoke_checks)

    def _noticed(self, need: Need, by_address=False) -> tuple[str, bool]:
        if self._covered(need, by_address):
            return "In the smoke test, before you decide.", False
        if by_address and self._covered(need):
            return ("Nobody is told. The smoke test tries the port only, and the port is open on the wrong machine too, "
                    "so the test passes."), True
        if by_address:
            return "Nobody is told. The connection opens and answers, only from the wrong machine.", True
        if need.kinds != {"tasks"}:
            return "When the first user needs it, after you have decided. It is not in the smoke test.", True
        runs = [(first_run(t, self.decided, self.sheet.date_order), t) for t in need.tasks]
        dated = [r for r in runs if r[0]]
        if not dated:
            return f"When the task {runs[0][1].name} runs next. Its schedule gives no date.", True
        run, task = min(dated, key=lambda r: r[0])
        days = (run.date() - self.sheet.old_server.switched_off.date()).days
        off = (f"{_count(days, 'day')} after the old server is switched off" if days > 0
               else "after you have decided to stay")
        return f"{when(run)}, when the task {task.name} runs. That is {off}.", True

    def _add(self, id, level, title, why, found=("", False), evidence=(), **more):
        shown = [Evidence(**vars(e)) for e in list(evidence)[:6]]
        self.findings.append(Finding(id=id, level=level, title=title, why=why, found_out=found[0], late=found[1],
                                     evidence=shown, **more))

    # Will it work from the new server?

    def _decide(self, flow):
        """Every group has to allow it: one can sit on the subnet and one on the network card."""
        return [(group, *group.decide(flow, self.reaches)) for group in self.groups.values()]

    def _allowed_by(self, decided) -> str:
        return ", ".join(f"Rule {rule}" for _, _, rule, _ in decided) or "No firewall in the plan"

    def check_need(self, need: Need):
        mark = lambda status, note="": self.status.__setitem__(id(need), (status, note))  # noqa: E731
        mark("ok", "")
        evidence = need.evidence
        if need.address is None:
            mark("ask", "Nobody knows this name")
            self._add(f"unknown:{need.label}", "hand", f"Nobody knows where {need.label} is",
                      "The name is in neither the hosts file nor the company DNS part of the move sheet.",
                      evidence=evidence, advice="Look it up on the old server and add it to company_dns.")
            return
        if need.address == self.old:
            mark("stop", "Still the old server")
            self._add(f"old:{need.port}", "stop", f"The app still calls the old server on port {need.port or '?'}",
                      f"The files name {need.label}. That is {self.sheet.old_server.name} itself. "
                      "It keeps working as long as the old server runs.",
                      (f"{when(self.sheet.old_server.switched_off)}, when the old server is switched off.", True),
                      evidence, advice=f"Change the setting to localhost or {self.new} before you copy the files.")
            return
        for name in sorted(need.names):
            target = self.new_hosts.get(name) or self.dns.get(name)
            if target == need.address:
                continue
            entry = [self.hosts[name][1]] if name in self.hosts else []
            if target is None:
                mark("stop", "No such name on the new server")
                self._add(f"noname:{name}", "stop", f"The new server cannot find {name}",
                          "Only the hosts file of the old server knows this name.", self._noticed(need),
                          entry + evidence, fix=fixes.hosts_line(name, need.address, None))
            else:
                mark("stop", f"Goes to {target} instead")
                self._add(f"wrong:{name}", "stop", f"{name} leads to another machine after the move",
                          f"The hosts file of the old server sends it to {need.address}. Company DNS, which the new "
                          f"server asks, says {target}.", self._noticed(need, True), entry + evidence,
                          fix=fixes.hosts_line(name, need.address, target))
        if need.port is None:
            mark("ask", "Port not known")
            self._add(f"port:{need.label}", "hand", f"The port of {need.label} is not in the files",
                      "A named SQL Server instance picks its port when it starts, so no firewall rule can be checked.",
                      evidence=evidence, advice="Read the port on that server and write it into the connection string.")
            return
        if is_private(need.address) and not any(need.address in net for net in self.reaches):
            mark("stop", "No route")
            self._add(f"noroute:{need.address}", "stop", f"The new server has no route to {need.label}",
                      f"{need.address} is in none of the networks the new server reaches.", self._noticed(need),
                      evidence, advice="Add the network to the VPN or the peering, then to reaches.")
            return
        decided = self._decide(Flow("Outbound", self.new, need.address, need.port))
        denied = [(g, priority) for g, access, _, priority in decided if access == "Deny"]
        if denied:
            group, _, rule, priority = next(d for d in decided if d[1] == "Deny")
            mark("stop", f"Blocked by {rule}")
            self._add(f"blocked:{need.address}:{need.port}", "stop", f"The firewall blocks {need.place}",
                      f"Rule {rule} (priority {priority}) in {group.name} denies it, and no rule before it allows it.",
                      self._noticed(need), evidence,
                      fix=fixes.allow_rule(denied, "Outbound", [self.new], need.address, need.port,
                                           f"Allow port {need.port} to {need.address} only"))
            return
        doubt = next((d for d in decided if d[1] == "Unknown"), None)
        if doubt:
            mark("ask", f"Cannot judge {doubt[2]}")
            self._add(f"undecided:{need.address}:{need.port}", "hand", f"Cannot tell if {need.place} is allowed",
                      f"It depends on rule {doubt[2]} in {doubt[0].name}. The plan gives no plain addresses there.",
                      evidence=evidence, advice="Try this connection by hand from the new network.")
        elif self.status[id(need)][0] == "ok":
            mark("ok", self._allowed_by(decided))

    def check_callers(self):
        by_port: dict = {}
        for (port, source), evidence in self.seen.inbound.items():
            by_port.setdefault(port, []).append((source, evidence))
        rows = []
        for port, callers in sorted(by_port.items()):
            blocked, doubtful, denied = [], [], {}
            for source, _ in callers:
                decided = self._decide(Flow("Inbound", source, self.new, port))
                for group, access, rule, priority in decided:
                    if access == "Deny":
                        blocked.append(source)
                        low = denied.get(group.name, (group, priority, rule))
                        denied[group.name] = min(low, (group, priority, rule), key=lambda d: d[1])
                    elif access == "Unknown":
                        doubtful.append(rule)
            evidence = [e for _, found in callers for e in found]
            blocked = list(dict.fromkeys(blocked))
            status = ("ok", self._allowed_by(decided))
            if blocked:
                who = ", ".join(map(str, blocked[:5])) + (f" and {len(blocked) - 5} more" if len(blocked) > 5 else "")
                group, priority, rule = next(iter(denied.values()))
                status = ("stop", f"Blocked by {rule}")
                self._add(
                    f"callers:{port}", "stop", f"The firewall blocks callers on port {port}",
                    f"{who} called the old server on this port. Rule {rule} (priority {priority}) in {group.name} "
                    "denies it.", ("When they call again, after you have opened the new server.", True),
                    [e for s, found in callers if s in blocked for e in found],
                    fix=fixes.allow_rule([(g, p) for g, p, _ in denied.values()], "Inbound", blocked, self.new, port,
                                         f"Allow port {port} from {_count(len(blocked), 'address', 'addresses')} only"))
            elif doubtful:
                status = ("ask", f"Cannot judge {doubtful[0]}")
                self._add(f"undecided:in:{port}", "hand", f"Cannot tell if callers on port {port} are allowed",
                          f"It depends on rule {doubtful[0]}. The plan gives no plain addresses there.",
                          evidence=evidence, advice="Try it by hand from one of the callers.")
            rows.append(Connection(
                direction="in", name=_count(len(callers), "caller"), address=str(callers[0][0]), port=port,
                documented=f"in:{port}" in self.documented, status=status[0], note=status[1],
                evidence=[Evidence(**vars(e)) for e in evidence[:4]], evidence_count=len(evidence)))
        return rows

    # Does Terraform destroy something, and does the clock work?

    def check_plan(self):
        other = []
        for resource in self.changes:
            actions = resource["change"]["actions"]
            if "delete" not in actions:
                continue
            address, kind = str(resource.get("address")), str(resource.get("type"))
            if not STATEFUL.match(kind):
                other.append(address)
                continue
            replaced = "create" in actions
            if "public_ip" in kind:
                before = (resource["change"].get("before") or {}).get("ip_address")
                known = f" ({before})" if before else ""
                loss = (f"The address the app is known by today{known} is gone, and Azure does not give it back. "
                        "Partners that let only the old address in will refuse the new server.")
            else:
                loss = "What is stored in it, and what points to it, goes with it."
            paths = resource["change"].get("replace_paths") or []
            cause = ", ".join(str(p[0]) for p in paths if isinstance(p, list) and p)
            because = (f" The code and Azure differ in {cause}, and that field can only be set when the resource is "
                       "made.") if cause else ""
            self._add(f"destroys:{address}", "stop", f"Terraform would {'replace' if replaced else 'delete'} {address}",
                      loss + because, ("When somebody runs terraform apply. That cannot be undone.", False),
                      fix=fixes.keep_value(resource),
                      advice="" if replaced else "Put it back into the code, or use a removed block that keeps it.")
        if other:
            self._add("deletes", "hand", f"Terraform also removes or replaces {_count(len(other), 'other resource')}",
                      ", ".join(other[:8]) + (" and more." if len(other) > 8 else "."),
                      advice="Read these lines of the plan before you approve it.")
        if not self.groups:
            self._add("nogroup", "hand", "The plan has no network security group",
                      "So nothing was blocked in this check. A firewall set up elsewhere may still block.",
                      advice="Plan the network and the server together, or check the rules by hand.")

    def check_clock(self):
        decision, steps = self.clock.decision, self.sheet.steps
        if decision is None:
            self._add("nodecision", "stop", "No step where somebody decides to stay or go back",
                      "Without it nobody knows until when the way back is open.",
                      advice="Mark the smoke test in the move sheet with decision: true.")
        elif decision.back_at is None:
            self._add("clock", "stop", "The way back is closed before you decide",
                      f'"{self.clock.one_way}" has no undo, and it comes before the decision at {self.at(decision.end)}.',
                      advice="Move that step behind the decision, or write down and rehearse how to undo it.")
        elif self.clock.spare < 0:
            self._add_overdue(decision, steps)
        off = self.sheet.old_server.switched_off
        back_at = decision.back_at if decision else None
        if back_at is not None and off < self.sheet.window.start + timedelta(minutes=back_at):
            self._add("offearly", "stop", f"{self.sheet.old_server.name} is switched off while you may still need it",
                      f"The move sheet switches it off on {when(off)}. If the smoke test fails, it has to serve users "
                      f"again at {self.at(back_at)}.", ("On the night, if the smoke test fails.", False),
                      advice="Keep the old server running until the decision is behind you, and the next month-end too.")
        end = self.clock.steps[-1].end
        if end > self.length:
            self._add("overrun", "stop", "The move itself is longer than the window",
                      f"Even if nothing fails, the last step ends {end - self.length} minutes too late.",
                      advice=self._longest())
        if self.clock.guesses:
            self._add("guesses", "hand", f"{_count(len(self.clock.guesses), 'time')} in the plan nobody has measured",
                      "; ".join(self.clock.guesses) + ". The clock uses the planned minutes for them.",
                      advice="Rehearse them once and write the minutes into the move sheet.")

    def _longest(self):
        step = max(self.sheet.steps, key=lambda s: s.minutes())
        return f'The longest step is "{step.name}" with {step.minutes()} minutes. Do most of it before the window opens.'

    def _add_overdue(self, decision, steps):
        paper = clock.run(steps, self.length, rehearsed=False)
        why = (f"You decide at {self.at(decision.end)}. Going back takes {decision.back_at - decision.end} minutes, so "
               f"{self.sheet.old_server.name} would serve users again at {self.at(decision.back_at)}. The window ends at "
               f"{self.at(self.length)}.")
        if paper.spare is not None and paper.spare >= 0:
            why += f" With the planned times it fits ({self.at(paper.decision.back_at)}). The rehearsal took longer."
        index = next(i for i, s in enumerate(steps) if s.decision)
        high = [i for i in range(index + 1) if (steps[i].dns_ttl_seconds or 0) > fixes.TTL]
        lowered = [s.model_copy(update={"dns_ttl_seconds": fixes.TTL}) if i in high else s for i, s in enumerate(steps)]
        gain = clock.run(lowered, self.length).spare - self.clock.spare
        fix = None
        if high and gain > 0:
            ttl = max(steps[i].dns_ttl_seconds for i in high)
            why += f" Most of it is waiting: caches keep the new address for {-(-ttl // 60)} minutes."
            fix = fixes.lower_ttl(high, ttl, self.sheet.window.start)
        self._add("clock", "stop", f"The way back ends {-self.clock.spare} minutes after the window", why,
                  ("On the night, if the smoke test fails.", False), fix=fix, advice="" if fix else self._longest())

    def check_gaps(self):
        empty = [n for n in ("connections", "webconfig", "tasks") if not self.files[n].strip()]
        if empty:
            names = {"connections": "open connections", "webconfig": "web.config", "tasks": "scheduled tasks"}
            self._add("empty", "hand", f"Not looked at: {', '.join(names[n] for n in empty)}",
                      "An empty file shows nothing. That is not the same as nothing being there.",
                      advice="Paste it below under Files.")
        if self.encrypted:
            self._add("encrypted", "hand", f"web.config has encrypted parts: {', '.join(self.encrypted[:5])}",
                      "What they connect to cannot be read here.",
                      advice="Decrypt a copy on the old server with aspnet_regiis -pdf and read it there.")
        if self.local:
            ports = sorted({f"port {r.port}" if r.port else "a local database" for r, _ in self.local})
            self._add("local", "hand", "The app uses something on the old server itself",
                      f"The files point to this machine: {', '.join(ports)}.",
                      evidence=[e for _, found in self.local for e in found],
                      advice="Make sure that it moves too, with its data.")
        if self.unread:
            paths = list(dict.fromkeys(p for p, _ in self.unread))
            self._add("unread", "hand", f"{_count(len(paths), 'script')} not read: {', '.join(paths[:4])}",
                      "A scheduled task runs it, and its text is not among the files. It may call other servers.",
                      evidence=[t.evidence for _, t in self.unread],
                      advice=f"Paste it under Files, Task scripts, below a line === {paths[0]}")
        entries = self._missing_checks()
        if entries:
            self._add("smoke", "hand", f"The smoke test leaves out {_count(len(entries), 'connection')}",
                      "What it does not try, you learn from users. An entry with @ also checks that the name leads to "
                      "the right machine.", advice="", fix=fixes.smoke_checks(entries))

    def _missing_checks(self):
        entries = []
        for need in self.needs.values():
            if need.address is None or need.port is None or need.address == self.old:
                continue
            pinned = any(name in self.hosts for name in need.names) and is_private(need.address)
            if not self._covered(need, pinned):
                entries.append(f"{need.label}:{need.port}" + (f"@{need.address}" if pinned else ""))
        return entries

    def smoke_script(self):
        rows = []
        for need in self.needs.values():
            if need.address is None or need.port is None or need.address == self.old:
                continue
            pin = str(need.address) if is_private(need.address) else ""
            name = need.label.replace("'", "''")
            rows.append(f"  @{{ Name = '{name}'; Port = {need.port}; Address = '{pin}' }}")
        return SMOKE.replace("ROWS", "\n".join(sorted(rows)))

    def result(self) -> Result:
        self.documented = {d.strip().lower() for d in self.sheet.documented if isinstance(d, str)}
        self.collect()
        for need in self.needs.values():
            self.check_need(need)
        incoming = self.check_callers()
        self.check_plan()
        self.check_clock()
        self.check_gaps()
        order = {"blocked": 0, "noname": 1, "wrong": 2, "noroute": 3, "old": 4, "callers": 5, "destroys": 6}
        self.findings.sort(key=lambda f: (f.level != "stop", order.get(f.id.split(":")[0], 9), f.fix is None))
        outgoing = []
        for need in self.needs.values():
            status, note = self.status[id(need)]
            known = {f"{host}:{need.port}" for host in {*need.names, str(need.address)}}
            outgoing.append(Connection(
                direction="out", name=need.label, address=str(need.address or "not known"), port=need.port,
                documented=bool(known & self.documented), status=status, note=note,
                evidence=[Evidence(**vars(e)) for e in need.evidence[:4]], evidence_count=len(need.evidence)))
        rank = {"stop": 0, "ask": 1, "ok": 2}
        outgoing.sort(key=lambda c: (rank[c.status], c.documented, c.name))
        stops = sum(f.level == "stop" for f in self.findings)
        return Result(
            application=self.sheet.application, old_name=self.sheet.old_server.name,
            verdict="no-go" if stops else "by-hand" if self.findings else "go",
            late=sum(f.late for f in self.findings if f.level == "stop"), findings=self.findings,
            connections=outgoing + incoming, clock=self.clock, start=self.sheet.window.start,
            smoke_script=self.smoke_script())


def _count(number: int, one: str, many: str | None = None) -> str:
    return f"{number} {one if number == 1 else many or one + 's'}"


SMOKE = """# Run on the new server before you decide. Exit code: number of failed checks.
$checks = @(
ROWS
)
$failed = 0
foreach ($c in $checks) {
  try { $found = @([Net.Dns]::GetHostAddresses($c.Name) | ForEach-Object { $_.ToString() }) } catch { $found = @() }
  $open = (Test-NetConnection $c.Name -Port $c.Port -WarningAction SilentlyContinue).TcpTestSucceeded
  if ($found.Count -eq 0) { $say = 'NAME NOT FOUND' }
  elseif ($c.Address -and $found -notcontains $c.Address) { $say = "WRONG MACHINE, got $found" }
  elseif (-not $open) { $say = 'PORT CLOSED' }
  else { $say = 'ok' }
  if ($say -ne 'ok') { $failed++ }
  '{0}:{1}  {2}' -f $c.Name, $c.Port, $say
}
exit $failed
"""
