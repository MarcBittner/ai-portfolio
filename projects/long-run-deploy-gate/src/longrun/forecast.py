"""What a merge does to the simulations that are running, and which way of shipping it is worth taking."""

import fnmatch
import math
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta

from . import cluster as clusterfile
from . import jobspec
from .cluster import Cluster, Node, Run
from .jobspec import Group, InputError, Spec

STEP = 300
HORIZON = 72 * 3600


@dataclass(frozen=True)
class Grace:
    """What the step before the merge changes for processes that are already running."""

    seconds: float | None = None
    signal: str | None = None


AS_STARTED = Grace()


def span(value: float) -> str:
    minutes, rest = divmod(round(value), 60)
    hours, minutes = divmod(minutes, 60)
    parts = [f"{hours} h" if hours else "", f"{minutes} min" if minutes else "", f"{rest} s" if rest else ""]
    return " ".join(([p for p in parts if p] or ["0 s"])[:2])


def count(number: int, word: str) -> str:
    return f"{number} {word}{'' if number == 1 else 's'}"


def names(items) -> str:
    items = list(dict.fromkeys(items))
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}" if items else ""


def _attribute(node: Node, text: str) -> str | None:
    text = str(text)
    if not text.startswith("${"):
        return text
    key = text[2:-1].strip()
    if key.startswith("meta."):
        return node.meta.get(key[5:], "")
    return {"node.datacenter": node.datacenter, "node.unique.name": node.name,
            "attr.unique.hostname": node.name}.get(key)


def meets(node: Node, rule: dict) -> bool | None:
    """True or false, or None for a rule that cannot be read from the cluster file."""
    left, right = _attribute(node, rule.get("attribute", "")), _attribute(node, rule.get("value", ""))
    operator = str(rule.get("operator", "="))
    if left is None or right is None or not rule.get("attribute"):
        return None
    if operator in ("=", "==", "is"):
        return left == right
    if operator in ("!=", "not"):
        return left != right
    if operator == "is_set":
        return left != ""
    if operator == "is_not_set":
        return left == ""
    if operator == "set_contains":
        return {v.strip() for v in right.split(",")} <= {v.strip() for v in left.split(",")}
    return None


def allows(spec: Spec, group: Group, node: Node) -> bool:
    """A rule the gate cannot read counts as met: better one warning too many than a part in the wrong place."""
    return (any(fnmatch.fnmatchcase(node.datacenter, str(dc)) for dc in spec.datacenters)
            and all(meets(node, rule) is not False for rule in group.constraints))


class Forecast:
    def __init__(self, running: Spec, merged: Spec, cluster: Cluster):
        self.running, self.merged, self.cluster = running, merged, cluster
        self.nodes = {node.name: node for node in cluster.nodes}
        self.changes = jobspec.compare(running, merged)
        self.other_job = any(c.effect == "other-job" for c in self.changes)
        self.runs = sorted(cluster.runs, key=lambda r: (self.group_of(r).name, r.index))
        for run in self.runs:
            if run.index >= self.group_of(run).count:
                raise InputError(f"Run {run.index} ({run.part}) is outside the count of "
                                 f'{self.group_of(run).count} in the running jobspec.')
        self.free = {n.name: {"cpu": n.cpu, "memory": n.memory, "gpus": n.gpus} for n in cluster.nodes}
        for item in cluster.others:
            self._take(self.free[item.node], item.model_dump(include={"cpu", "memory", "gpus"}))
        for run in self.runs:
            self._take(self.free[run.node], self.group_of(run).ask)
        for name, left in self.free.items():
            short = [key for key, value in left.items() if value < 0]
            if short:
                raise InputError(f"The work listed on {name} needs more {names(short)} than the node has.")

    def group_of(self, run: Run) -> Group:
        if run.group is None and len(self.running.groups) == 1:
            return next(iter(self.running.groups.values()))
        if run.group not in self.running.groups:
            raise InputError(f"Run {run.index} ({run.part}) needs a group that is in the running jobspec.")
        return self.running.groups[run.group]

    @staticmethod
    def _take(left: dict, ask: dict, sign: int = 1):
        for key in left:
            left[key] -= sign * ask[key]

    def _place(self, free: dict, group: Group, home: str | None = None) -> str | None:
        """Book room for one new allocation. Nomad may pick another node; only whether one fits matters here."""
        fits = [n for n in self.cluster.nodes if allows(self.merged, group, n)
                and all(free[n.name][key] >= value for key, value in group.ask.items())]
        if not fits:
            return None
        best = min(fits, key=lambda n: (n.name != home, not n.cleared, free[n.name]["gpus"], free[n.name]["memory"]))
        self._take(free[best.name], group.ask)
        return best.name

    def leaks(self) -> list[dict]:
        found = []
        for run in self.runs:
            group = self.merged.groups.get(self.group_of(run).name)
            if not run.controlled or group is None or self.running.dispatched or self.other_job:
                continue
            for node in self.cluster.nodes:
                big_enough = node.cpu >= group.ask["cpu"] and node.memory >= group.ask["memory"] \
                    and node.gpus >= group.ask["gpus"]
                if not node.cleared and big_enough and allows(self.merged, group, node):
                    found.append({"index": run.index, "part": run.part, "node": node.name, "group": group.name})
        return found

    def fate(self, run: Run) -> str:
        """What the scheduler does to this run: kept, replaced or stopped."""
        if self.running.dispatched or self.other_job:
            return "kept"
        group = self.merged.groups.get(self.group_of(run).name)
        if group is None or run.index >= group.count:
            return "stopped"
        for change in self.changes:
            if change.effect == "replace" and change.group in (None, group.name):
                return "replaced"
        return "kept" if allows(self.merged, group, self.nodes[run.node]) else "replaced"

    def stop(self, run: Run, at: datetime, better: Grace) -> dict:
        """The stop itself. All settings are those of the old process, never those of the merge."""
        group = self.group_of(run)
        asked = run.kill_timeout if run.kill_timeout is not None else group.main.kill_timeout
        clamp = self.nodes[run.node].max_kill_timeout
        if better.seconds is not None:
            asked, clamp = max(asked, better.seconds), max(clamp, better.seconds)
        signal = better.signal or group.main.kill_signal
        grace = min(asked, clamp)
        if run.saves_on is None:
            cause = "never-saves"
        elif run.saves_on != signal:
            cause = "wrong-signal"
        elif run.save_takes <= grace:
            cause = "saved"
        else:
            cause = "clamped" if run.save_takes <= asked else "too-short"
        saved = cause == "saved"
        done = (at - run.started).total_seconds()
        kept = done if saved else (done // run.checkpoint_every) * run.checkpoint_every if run.checkpoint_every else 0
        # A solver that ignores the signal, or is still saving, lives until SIGKILL.
        dies_after = run.save_takes if saved else grace
        return {"signal": signal, "asked": asked, "clamp": clamp, "grace": grace, "cause": cause, "saved": saved,
                "lost": done - kept, "dies_after": dies_after, "stops_at": at.isoformat()}

    def play(self, start: datetime, better: Grace = AS_STARTED) -> list[dict]:
        """Walk through the rollout in the order Nomad takes and say what happens to each run."""
        rows, free = [], {name: dict(left) for name, left in self.free.items()}
        for group in self.running.groups.values():
            new = self.merged.groups.get(group.name)
            mine = [run for run in self.runs if self.group_of(run) is group]
            fates = {run.index: self.fate(run) for run in mine}
            replaced = [run for run in mine if fates[run.index] == "replaced"]
            clock, waiting = start, None
            batch = self.merged.type == "batch"
            slow = bool(new and replaced) and self.too_slow(new)
            canary = 0 if batch or not new or not replaced else int(new.update.get("canary", 0))
            if canary:
                if not self._place(free, new):
                    waiting = "no-room"
                elif str(new.update.get("auto_promote", False)).lower() != "true":
                    waiting = "until-promoted"
                elif slow:
                    waiting = "gave-up"
                else:
                    clock += timedelta(seconds=self._settle(new))
            parallel = len(replaced) if batch else int(new.update.get("max_parallel", 1)) if new else 1
            # In Nomad max_parallel = 0 means all at once.
            parallel = parallel or max(len(replaced), 1)
            slowest = 0.0
            for position, run in enumerate(replaced):
                if position and position % parallel == 0:
                    clock += timedelta(seconds=slowest + self._settle(new))
                    slowest = 0.0
                    if slow and not waiting:
                        waiting = "gave-up"
                if waiting:
                    rows.append(self._row(run, waiting))
                    continue
                self._take(free[run.node], group.ask, -1)
                target = self._place(free, new, run.node)
                if target is None:
                    self._take(free[run.node], group.ask)
                    rows.append(self._row(run, "no-room"))
                    if not batch:
                        waiting = "behind"
                    continue
                if run.ends <= clock:
                    rows.append(self._row(run, "finished"))
                    continue
                stop = self.stop(run, clock, better)
                slowest = max(slowest, stop["dies_after"])
                delay = stop["dies_after"] + self.cluster.timing.start_up + stop["lost"]
                rows.append(self._row(run, "replaced", stop, run.ends + timedelta(seconds=delay)))
            for run in mine:
                if fates[run.index] == "stopped":
                    done = run.ends <= start
                    rows.append(self._row(run, "finished" if done else "stopped",
                                          None if done else self.stop(run, start, better)))
                elif fates[run.index] == "kept":
                    rows.append(self._row(run, "kept"))
        return sorted(rows, key=lambda r: (r["group"], r["index"]))

    def too_slow(self, group: Group) -> bool:
        """Nomad fails a service rollout when a new worker is not healthy before healthy_deadline."""
        limit = jobspec.seconds(group.update.get("healthy_deadline", "5m"), "healthy_deadline")
        return self.merged.type == "service" and self._settle(group) > limit

    def gives_up(self, rows: list[dict]) -> list[str]:
        moved = {r["group"] for r in rows if r["fate"] in ("replaced", "gave-up")}
        return [name for name in sorted(moved) if self.too_slow(self.merged.groups[name])]

    def _settle(self, group: Group) -> float:
        healthy = jobspec.seconds(group.update.get("min_healthy_time", "10s"), "min_healthy_time")
        return self.cluster.timing.start_up + healthy

    def _row(self, run: Run, fate: str, stop: dict | None = None, new_end: datetime | None = None) -> dict:
        end = new_end or run.ends
        late = 0.0
        if new_end and run.needed_by and run.ends <= run.needed_by:
            late = max(0.0, (new_end - run.needed_by).total_seconds())
        empty = {"signal": None, "asked": None, "clamp": None, "grace": None, "cause": None, "saved": False,
                 "lost": 0.0, "dies_after": 0.0, "stops_at": None}
        return {"index": run.index, "group": self.group_of(run).name, "part": run.part, "machine": run.machine,
                "node": run.node, "gpus": self.group_of(run).ask["gpus"], "fate": fate, "late": late,
                "new_end": end.isoformat(), **(stop or empty)}

    def judge(self, rows: list[dict], leaks: list) -> dict:
        lost = sum(r["lost"] for r in rows)
        problems = []
        if leaks:
            problems.append("controlled parts may leave")
        if any(r["fate"] in ("no-room", "behind") for r in rows):
            problems.append("no node fits the new version")
        if self.gives_up(rows):
            problems.append("Nomad gives up on the rollout")
        if any(r["fate"] == "stopped" for r in rows):
            problems.append("a run stops and no worker takes over")
        if lost > self.cluster.policy.max_lost_work:
            problems.append(f"{span(lost)} runs again, more than the {span(self.cluster.policy.max_lost_work)} you accept")
        late = [r for r in rows if r["late"]]
        if late:
            problems.append(f"{names(r['machine'] or r['part'] for r in late)} would wait")
        return {"runs": rows, "lost": lost, "lost_gpu": sum(r["lost"] * r["gpus"] for r in rows),
                "late_total": sum(r["late"] for r in rows), "ok": not problems, "problems": problems}

    def way(self, key: str, title: str, start: datetime, leaks: list, better: Grace = AS_STARTED, **extra) -> dict:
        rows = self.play(start, better)
        done = start
        for row in rows:
            if row["stops_at"]:
                rest = self._settle(self.merged.groups[row["group"]]) if row["fate"] == "replaced" else 0
                done = max(done, datetime.fromisoformat(row["stops_at"]) + timedelta(seconds=row["dies_after"] + rest))
        stuck = self.gives_up(rows) or any(r["fate"] in ("no-room", "behind", "until-promoted") for r in rows)
        # A worker that finished may hold a new case by then, which the cluster file cannot know.
        return {"id": key, "title": title, "possible": True, "why": "", "starts_at": start.isoformat(),
                "done_at": None if stuck else done.isoformat(), "idle": any(r["fate"] == "finished" for r in rows),
                **self.judge(rows, leaks), **extra}

    def nothing(self, key: str, title: str, why: str) -> dict:
        return {"id": key, "title": title, "possible": False, "why": why, "starts_at": None, "done_at": None,
                "runs": [], "lost": 0, "lost_gpu": 0, "late_total": 0, "ok": False, "problems": [why]}

    def timeline(self, leaks: list) -> list[dict]:
        now = self.cluster.now
        last = max([r.ends for r in self.runs], default=now)
        length = min(HORIZON, max(0.0, (last - now).total_seconds()) + STEP)
        step = max(STEP, STEP * math.ceil(length / 300 / STEP))
        points = []
        for offset in range(0, int(length) + step, step):
            at = now + timedelta(seconds=offset)
            seen = self.judge(self.play(at), leaks)
            points.append({"at": at.isoformat(), "lost": seen["lost"], "late": seen["late_total"], "ok": seen["ok"]})
        return points

    def save_first(self, now_way: dict, leaks: list, running_text: str) -> dict:
        title = "Save first, then ship"
        by_index = {(self.group_of(r).name, r.index): r for r in self.runs}
        hit = [by_index[r["group"], r["index"]] for r in now_way["runs"]
               if r["fate"] in ("replaced", "stopped") and not r["saved"]]
        able = [r for r in hit if r.saves_on]
        if not hit:
            return self.nothing("save-first", title, "No running simulation would lose work.")
        if not able:
            return self.nothing("save-first", title, "These solvers do not save on any signal.")
        signals = [r.saves_on for r in able]
        signal = max(sorted(set(signals)), key=signals.count)
        grace = max(60, math.ceil(max(r.save_takes for r in able) * 2 / 60) * 60)
        text = running_text
        for group in {self.group_of(r).name: self.group_of(r) for r in able}.values():
            header = f'task "{group.main.name}"'
            if len([1 for g in self.running.groups.values() if group.main.name in g.tasks]) > 1:
                return self.nothing("save-first", title, f"{header} is in more than one group, so edit it by hand.")
            if group.main.kill_timeout < grace:
                text = jobspec.set_in_block(text, header, "kill_timeout", f'kill_timeout = "{grace // 60}m"')
            if group.main.kill_signal != signal:
                text = jobspec.set_in_block(text, header, "kill_signal", f'kill_signal = "{signal}"')
        first = jobspec.parse(text, "step one")
        if any(c.effect != "in-place" for c in jobspec.compare(self.running, first)):
            return self.nothing("save-first", title, "The jobspec could not be edited safely, so change it by hand.")
        # The merge's own values would come too late: a running process keeps what it was started with.
        restart = list(dict.fromkeys(r.node for r in hit))
        raise_on = [n for n in restart if self.nodes[n].max_kill_timeout < grace]
        start = self.cluster.now + timedelta(seconds=self.cluster.timing.prepare)
        return self.way("save-first", title, start, leaks, Grace(grace, signal), grace=grace, signal=signal,
                        step_one=text if text != running_text else None, restart=restart, raise_on=raise_on,
                        client_config=f'client {{\n  max_kill_timeout = "{grace // 60}m"\n}}\n' if raise_on else None)

    def beside(self, leaks: list) -> dict:
        title = "Run both versions side by side"
        moved = [r for r in self.runs if self.fate(r) == "replaced"]
        if not moved:
            return self.nothing("beside", title, "No running simulation is replaced, so there is no need.")
        free, room, wanted = {name: dict(left) for name, left in self.free.items()}, 0, 0
        for group in self.merged.groups.values():
            wanted += group.count
            for _ in range(min(group.count, 60)):
                if self._place(free, group) is None:
                    break
                room += 1
        why = f"There is free room for {room} of {wanted} new workers."
        if not room:
            return self.nothing("beside", title, why)
        how = ("Give the merged job a new name. Stop the old job when its last run is done."
               if self.merged.type == "batch" else
               f"Set canary = {room} and auto_promote = false. Promote when the last old run is done.")
        done = max(max(r.ends for r in moved), self.cluster.now)
        rows = [self._row(r, "kept") for r in self.runs]
        return {"id": "beside", "title": title, "possible": True, "why": f"{why} {how}",
                "starts_at": self.cluster.now.isoformat(), "done_at": done.isoformat(), **self.judge(rows, leaks)}


def suggest(forecast: Forecast, leaks: list, merged_text: str) -> dict | None:
    """The constraint that keeps controlled parts on cleared nodes, if one label tells the nodes apart."""
    if not leaks:
        return None
    cleared = [n for n in forecast.cluster.nodes if n.cleared]
    rest = [n for n in forecast.cluster.nodes if not n.cleared]
    for key in cleared[0].meta if cleared else ():
        value = cleared[0].meta[key]
        if value and all(n.meta.get(key) == value for n in cleared) and all(n.meta.get(key) != value for n in rest):
            text = merged_text
            line = f'constraint {{\n  attribute = "${{meta.{key}}}"\n  value     = "{value}"\n}}'
            try:
                for group in sorted({leak["group"] for leak in leaks}):
                    text = jobspec.set_in_block(text, f'group "{group}"', None, line)
                if Forecast(forecast.running, jobspec.parse(text, "merged"), forecast.cluster).leaks():
                    return None
            except InputError:
                return None
            return {"text": text, "line": line}
    return None


def verdict(ways: list[dict], recommended: str | None, leaks: list) -> dict:
    now = ways[0]
    hit = [r for r in now["runs"] if r["fate"] in ("replaced", "stopped")]
    dead = [r for r in hit if r["lost"]]
    late = [r for r in now["runs"] if r["late"]]
    reasons = []
    if leaks:
        parts, nodes = names(x["part"] for x in leaks), names(x["node"] for x in leaks)
        reasons.append(f"Export-controlled work may leave: nothing stops Nomad from starting {parts} on {nodes}.")
    if any(r["fate"] == "no-room" for r in now["runs"]):
        reasons.append("No allowed node has room for the new version. Nomad keeps the old run and the rollout stands still.")
    slow = next((p for p in now["problems"] if p.startswith("Nomad gives up")), None)
    if slow:
        reasons.append("Nomad would give up on the rollout: start_up and min_healthy_time together are longer than "
                       "healthy_deadline (5m if the update block does not set it). Raise healthy_deadline in the merge.")
    if any(r["fate"] == "until-promoted" for r in now["runs"]):
        reasons.append("The old runs keep running until someone promotes the canary. Promoting stops them, "
                       "so promote after the last one is done.")
    if dead:
        reasons.append(f"{count(len(dead), 'running simulation')} would be killed before saving. {span(now['lost'])} of "
                       f"solving runs again ({now['lost_gpu'] / 3600:.0f} GPU-hours).")
    if late:
        reasons.append("The floor waits: " + ", ".join(
            f"{r['machine'] or r['part']} for {span(r['late'])}" for r in late) + ".")
    if recommended == "now":
        if not reasons:
            reasons = [f"{count(len(hit), 'running simulation')} will restart from a checkpoint and lose nothing." if hit
                       else "No running simulation is stopped by this merge."]
        return {"level": "go", "title": "Ship it now", "reasons": reasons}
    if recommended:
        return {"level": "hold", "title": "Do not ship it yet", "reasons": reasons}
    return {"level": "stop", "title": "Do not ship this merge", "reasons": reasons}


def check(running_text: str, merged_text: str, cluster_text: str, ship_at: str | None = None) -> dict:
    running, merged = jobspec.parse(running_text, "running"), jobspec.parse(merged_text, "merged")
    cluster = clusterfile.load(cluster_text)
    forecast = Forecast(running, merged, cluster)
    leaks = forecast.leaks()
    now = forecast.way("now", "Ship it now", cluster.now, leaks)
    line = forecast.timeline(leaks)
    ways = [now, forecast.save_first(now, leaks, running_text)]
    if now["ok"]:
        ways.append(forecast.nothing("wait", "Wait for a quiet moment", "There is no reason to wait."))
    else:
        quiet = next((p for p in line if p["ok"]), None)
        ways.append(forecast.way("wait", "Wait for a quiet moment", datetime.fromisoformat(quiet["at"]), leaks)
                    if quiet else forecast.nothing("wait", "Wait for a quiet moment", "Waiting does not solve this."))
    ways.append(forecast.beside(leaks))
    good = [w for w in ways if w["ok"]]
    recommended = min(good, key=lambda w: (w["done_at"] or "never") if w["id"] != "now" else "")["id"] if good else None
    if ship_at:
        try:
            at = datetime.fromisoformat(ship_at)
        except ValueError:
            raise InputError(f'"{ship_at}" is not a time.') from None
        if at.tzinfo or not cluster.now <= at <= cluster.now + timedelta(days=30):
            raise InputError("The ship time must be shop time, not before now and within 30 days.")
        ways.append(forecast.way("chosen", "Ship at the time you picked", at, leaks))
    unread = sorted({str(rule.get("attribute") or rule.get("operator", "?")) for g in merged.groups.values()
                     for rule in g.constraints for n in cluster.nodes if meets(n, rule) is None})
    notes = running.notes + merged.notes
    if unread:
        notes.append(f"The cluster file does not say whether nodes meet the rule on {names(unread)}. Counted as met.")
    if any(not c.measured for c in forecast.changes):
        notes.append("A changed field was not in the recorded Nomad cases. Counted as a replace, to be safe.")
    return {
        "job": running.name, "now": cluster.now.isoformat(),
        "policy": {"max_lost_work": cluster.policy.max_lost_work},
        "verdict": verdict(ways, recommended, leaks), "recommended": recommended, "ways": ways,
        "changes": [asdict(c) for c in forecast.changes], "leaks": leaks,
        "fix": suggest(forecast, leaks, merged_text), "timeline": line, "notes": notes,
        "runs": [r.model_dump(mode="json") | {"group": forecast.group_of(r).name} for r in forecast.runs],
    }
