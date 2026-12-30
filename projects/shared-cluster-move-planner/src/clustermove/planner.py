from __future__ import annotations

import csv
import io
import math
import re

from pydantic import BaseModel, Field

# Made-up monthly list prices.
NODES = {"m-16x64": (16, 64, 560.0), "r-16x128": (16, 128, 730.0), "m-32x128": (32, 128, 1120.0)}
VM_VCPU_USD, VM_GIB_USD, DISK_GIB_USD, CONTROL_PLANE_USD = 34.0, 4.5, 0.09, 73.0
RESERVED_CPU, RESERVED_MEM = 1.0, 4.0
NUMBERS = ("vm_vcpu", "vm_gib", "cpu_p95", "mem_p95_gib", "data_gib")
COLUMNS = ("name", *NUMBERS, "class")
NAME = re.compile(r"[a-z][a-z0-9-]{0,38}[a-z0-9]")
MAX_ROWS = 200


class Settings(BaseModel):
    node: str = "r-16x128"
    headroom_pct: int = Field(default=30, ge=0, le=200)
    spare_node: bool = True
    separate_regulated: bool = True
    wave_size: int = Field(default=4, ge=1, le=50)
    copy_mb_s: int = Field(default=120, ge=1, le=10000)
    window_hours: int = Field(default=4, ge=1, le=72)


class InputError(ValueError):
    pass


def parse(text: str) -> list[dict]:
    rows = [r for r in csv.reader(io.StringIO(text.strip())) if any(c.strip() for c in r)]
    if not rows or tuple(c.strip() for c in rows[0]) != COLUMNS:
        raise InputError("line 1: the header must be " + ",".join(COLUMNS))
    if len(rows) == 1:
        raise InputError("line 2: add at least one install under the header")
    if len(rows) - 1 > MAX_ROWS:
        raise InputError(f"line {MAX_ROWS + 2}: at most {MAX_ROWS} installs")
    out, seen = [], set()
    for line, row in enumerate(rows[1:], start=2):
        if len(row) != len(COLUMNS):
            raise InputError(f"line {line}: expected {len(COLUMNS)} values, got {len(row)}")
        item: dict = dict(zip(COLUMNS, (c.strip() for c in row), strict=True))
        if not NAME.fullmatch(item["name"]):
            raise InputError(f"line {line}, name: use 2 to 40 lower-case letters, digits or hyphens, starting with a letter")
        if item["name"] in seen:
            raise InputError(f"line {line}, name: {item['name']} appears twice")
        seen.add(item["name"])
        for key in NUMBERS:
            try:
                value = float(item[key])
            except ValueError:
                value = math.nan
            if not 0 < value <= 1_000_000:
                raise InputError(f"line {line}, {key}: enter a number above 0")
            item[key] = value
        if item["class"] not in ("standard", "regulated"):
            raise InputError(f"line {line}, class: enter standard or regulated")
        out.append(item)
    return out


def _request(item: dict, headroom_pct: int) -> tuple[float, float]:
    factor = 1 + headroom_pct / 100
    return math.ceil(item["cpu_p95"] * factor * 10) / 10, float(math.ceil(item["mem_p95_gib"] * factor))


def pack(pods: list[dict], cpu: float, mem: float, limit: int | None = None) -> list[dict] | None:
    """First-fit decreasing by the larger of the two shares. None when `limit` nodes are not enough."""
    nodes: list[dict] = []
    for pod in sorted(pods, key=lambda p: (-max(p["cpu"] / cpu, p["mem"] / mem), p["name"])):
        for node in nodes:
            if node["cpu"] + pod["cpu"] <= cpu + 1e-9 and node["mem"] + pod["mem"] <= mem + 1e-9:
                break
        else:
            if limit is not None and len(nodes) >= limit:
                return None
            node = {"cpu": 0.0, "mem": 0.0, "pods": []}
            nodes.append(node)
        node["cpu"] = round(node["cpu"] + pod["cpu"], 1)
        node["mem"] += pod["mem"]
        node["pods"].append(pod["name"])
    return nodes


def _copy_hours(item: dict, settings: Settings) -> float:
    return item["data_gib"] * 1024 / settings.copy_mb_s / 3600


def waves(movers: list[dict], settings: Settings) -> list[dict]:
    """Smallest and least sensitive first; a wave of one goes before the rest."""
    order = sorted(movers, key=lambda i: (i["class"] == "regulated", i["data_gib"], i["cpu_p95"], i["name"]))
    out: list[dict] = []
    group: list[dict] = []
    for item in order:
        hours = _copy_hours(item, settings)
        full = out and group and (
            len(group) >= settings.wave_size
            or sum(_copy_hours(i, settings) for i in group) + hours > settings.window_hours
            or item["class"] != group[0]["class"]
        )
        if full:
            out.append(_wave(len(out) + 1, group, settings))
            group = []
        group.append(item)
        if not out:
            out.append(_wave(1, group, settings))
            group = []
    if group:
        out.append(_wave(len(out) + 1, group, settings))
    return out


def _wave(number: int, group: list[dict], settings: Settings) -> dict:
    total = sum(_copy_hours(i, settings) for i in group)
    slow = [i["name"] for i in group if _copy_hours(i, settings) > settings.window_hours]
    return {
        "number": number,
        "canary": number == 1,
        "installs": [i["name"] for i in group],
        "class": group[0]["class"],
        "data_gib": round(sum(i["data_gib"] for i in group)),
        "copy_hours": round(total, 1),
        "precopy": slow,
    }


def plan(text: str, settings: Settings) -> dict:
    if settings.node not in NODES:
        raise InputError("node: choose " + ", ".join(NODES))
    items = parse(text)
    size_cpu, size_mem, node_usd = NODES[settings.node]
    cpu, mem = size_cpu - RESERVED_CPU, size_mem - RESERVED_MEM
    movers, stays, pools = [], [], {}
    for item in items:
        need_cpu, need_mem = _request(item, settings.headroom_pct)
        if need_cpu > cpu or need_mem > mem:
            what = f"{need_cpu:g} vCPU" if need_cpu > cpu else f"{need_mem:g} GiB"
            free = f"{cpu:g} vCPU" if need_cpu > cpu else f"{mem:g} GiB"
            reason = f"asks for {what} with headroom; one {settings.node} node has {free} free"
            stays.append({"name": item["name"], "reason": reason})
            continue
        movers.append(item)
        pool = "regulated" if settings.separate_regulated and item["class"] == "regulated" else "shared"
        pools.setdefault(pool, []).append({"name": item["name"], "cpu": need_cpu, "mem": need_mem})
    packed, node_count = [], 0
    for name in sorted(pools, reverse=True):
        nodes = pack(pools[name], cpu, mem) or []
        spare = 1 if settings.spare_node else 0
        survives = bool(spare) or (len(nodes) > 1 and pack(pools[name], cpu, mem, len(nodes) - 1) is not None)
        node_count += len(nodes) + spare
        packed.append({"pool": name, "nodes": nodes, "spare": spare, "survives_one_node_loss": survives})

    def vm_usd(i: dict) -> float:
        return i["vm_vcpu"] * VM_VCPU_USD + i["vm_gib"] * VM_GIB_USD

    disks = sum(i["data_gib"] for i in items) * DISK_GIB_USD
    before = sum(vm_usd(i) for i in items) + disks
    cluster = node_count * node_usd + (CONTROL_PLANE_USD if movers else 0)
    after = cluster + sum(vm_usd(i) for i in items if i not in movers) + disks
    return {
        "node": {"type": settings.node, "cpu_free": cpu, "mem_free": mem},
        "moving": len(movers),
        "total": len(items),
        "node_count": node_count,
        "pools": packed,
        "stays": stays,
        "waves": waves(movers, settings),
        "cost": {"before": round(before), "after": round(after), "saved": round(before - after)},
        "tenants": [
            {"name": i["name"], "class": i["class"], "cpu": cpu_ask, "mem": mem_ask}
            for i in movers
            for cpu_ask, mem_ask in [_request(i, settings.headroom_pct)]
        ],
    }
