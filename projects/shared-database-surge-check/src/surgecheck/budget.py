"""Can one site grow without taking database connections away from the sites next to it?"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from . import artefacts as a

BUSY_TARGET = 0.7
CONNECTION_MB = 10
MEMORY_SHARE = 0.9


@dataclass(frozen=True)
class Load:
    learners: int
    seconds_between_pages: float
    page_ms: float
    database_ms: float

    @property
    def pages_per_second(self) -> float:
        return self.learners / self.seconds_between_pages


@dataclass
class Finding:
    code: str
    blocks: bool
    title: str
    detail: str


@dataclass
class Row:
    site: str
    connections: int
    ceiling: int
    how: str
    clients: int = 0
    pooled: bool = False


@dataclass
class Result:
    server: a.Server
    site: a.Site
    config: a.SiteConfig
    usable: int
    neighbours_smallest: int
    site_ceiling: int
    pods_at_peak: int
    first_refused_pod: int | None
    everyone_ceiling: int
    workers_needed: int
    pods_needed: int
    learners_carried: int
    memory_mb: int
    memory_limit_mb: int
    pool: a.Pool | None
    pooler_pods: int
    cron_pooled: bool
    site_clients: int
    neighbours: list[Row]
    findings: list[Finding] = field(default_factory=list)
    not_counted: list[str] = field(default_factory=list)

    @property
    def total(self) -> int:
        return self.neighbours_smallest + self.site_ceiling

    @property
    def max_connections(self) -> int:
        return self.server.max_connections

    @property
    def verdict(self) -> str:
        return "hold" if any(f.blocks for f in self.findings) else "go"


def up(x: float) -> int:
    return math.ceil(x - 1e-9)


def label(host: str) -> str:
    return host.split(":")[0].split(".")[0]


def pooled(host: str) -> bool:
    return label(host).startswith("pgbouncer")


def server_of(site: a.Site, pooler: a.Pooler) -> str:
    if pooled(site.db_host):
        pool = pooler.pool(site.db_name)
        if not pool:
            raise a.InputError(f"pgbouncer.ini has no [databases] line for {site.db_name}, which {site.name} uses.")
        return label(pool.host)
    return label(site.db_host)


def connections(site: a.Site, pods: int, pooler: a.Pooler) -> tuple[int, int, str]:
    """Server connections and PgBouncer clients of one site with `pods` pods and every worker busy."""
    web, direct, clients, parts = pods * site.workers, 0, 0, []
    for count, host, text in ((web, site.db_host, f"{pods} pods x {site.workers} workers"),
                              (site.cron, site.cron_host, f"{site.cron} cron")):  # fmt: skip
        if not count:
            continue
        parts.append(text)
        if pooled(host):
            clients += count
        else:
            direct += count
    how = " + ".join(parts) or "no pods"
    if clients:
        pool = pooler.pool(site.db_name)
        size = pool.size * pooler.pods
        how += f", at most {pool.size} x {pooler.pods} PgBouncer pods"
        return direct + min(clients, size), clients, how
    return direct, 0, how


def config_findings(cfg: a.SiteConfig, mode: str, cron_pooled: bool, ignore: str) -> list[Finding]:
    out = []
    if not cfg.options_in_database and "options" not in ignore:
        out.append(Finding(
            "startup_options", False, "Check the PgBouncer version",
            "The site sends an options string when it connects, because config.php does not set dbhandlesoptions. "
            "Old PgBouncer versions refuse that. The version in the rehearsal, 1.26, accepts it.",
        ))  # fmt: skip
    if mode == "session":
        return out
    lock = cfg.lock_factory
    if lock is None or "postgres_lock" in lock or "auto" in lock:
        said = "sets postgres_lock_factory" if lock and "postgres_lock" in lock else "leaves the choice open"
        out.append(Finding(
            "task_lock", cron_pooled, "Two cron runners can run the same task",
            f"config.php {said}, so the lock belongs to a database session. With pool_mode = {mode} "
            "two runners can share one session, and both get the lock. Reminders go out twice, or a lock is "
            "never given back." + ("" if cron_pooled else " Cron still connects directly, so it is safe there."),
        ))  # fmt: skip
    if cfg.fetch_buffer > 0:
        out.append(Finding(
            "cursors", True, "Large exports lose their cursor",
            f"fetchbuffersize is {cfg.fetch_buffer}, so big result sets are read through a cursor. The cursor lives in "
            "one database session, and the next read may land in another.",
        ))  # fmt: skip
    if cfg.session_handler and "database" in cfg.session_handler:
        out.append(Finding(
            "login_sessions", True, "Login sessions hold a database lock",
            "session_handler_class keeps logins in the database under a session lock. Move them to Redis first.",
        ))  # fmt: skip
    return out


def pick(sites: list[a.Site], name: str) -> a.Site:
    for site in sites:
        if site.name == name:
            return site
    raise a.InputError(f"sites.yaml has no site called {name[:80]!r}. It has: {', '.join(s.name for s in sites[:12])}.")


def check(files: dict[str, str], site_name: str, load: Load) -> Result:
    sites, pooler_pods = a.read_sites(files["sites"])
    pooler = a.read_pooler(files.get("pgbouncer", ""), pooler_pods)
    cfg = a.read_config(files.get("config", ""))
    site = pick(sites, site_name)
    identifier = server_of(site, pooler)
    servers = a.read_server(files["database"], identifier)
    if not servers:
        have = ", ".join(s.identifier for s in a.read_server(files["database"]))
        raise a.InputError(
            f"{site.name} connects to {identifier!r}, but database.tf describes {have}. "
            "The first part of the host name must equal the identifier."
        )
    server = servers[0]
    usable = max(0, server.max_connections - server.reserved)

    rows, elsewhere = [], []
    for other in sites:
        if other is site:
            continue
        if server_of(other, pooler) != identifier:
            elsewhere.append(other.name)
            continue
        smallest, _, how = connections(other, other.pods_min, pooler)
        ceiling, clients, _ = connections(other, other.rollout(other.pods_max), pooler)
        rows.append(Row(other.name, smallest, ceiling, how, clients, pooled(other.db_host)))

    peak = site.rollout(site.pods_max)
    mine, my_clients, _ = connections(site, peak, pooler)
    neighbours = sum(r.connections for r in rows)
    total = neighbours + mine
    first = next((p for p in range(1, peak + 1) if neighbours + connections(site, p, pooler)[0] > usable), None)

    busy_workers = load.pages_per_second * load.page_ms / 1000
    workers_needed = up(busy_workers / BUSY_TARGET)
    pods_needed = up(workers_needed / site.workers)
    capacity = site.pods_max * site.workers * BUSY_TARGET
    carried = math.floor(capacity / (load.page_ms / 1000) * load.seconds_between_pages + 1e-6)

    memory = round(server.shared_buffers_mb + server.max_connections * (CONNECTION_MB + server.work_mem_mb))
    web_pooled, cron_pooled = pooled(site.db_host), pooled(site.cron_host) and site.cron > 0
    pool = pooler.pool(site.db_name) if web_pooled or cron_pooled else None

    r = Result(
        server, site, cfg, usable, neighbours, mine, peak, first, sum(r.ceiling for r in rows) + mine, workers_needed,
        pods_needed, carried, memory, int(server.memory_mb * MEMORY_SHARE), pool, pooler.pods, cron_pooled, my_clients,
        rows, not_counted=elsewhere,
    )  # fmt: skip
    add = r.findings.append
    if total > usable:
        who = f"{len(rows)} other site{'' if len(rows) == 1 else 's'}" if rows else "this site"
        add(Finding(
            "neighbours", True, f"From pod {first}, {who} on {identifier} can be refused a connection",
            f"The server can give {usable} connections. The other sites need {neighbours} at their smallest size. "
            f"This site can take {mine}, which makes {total}: {total - usable} too many.",
        ))  # fmt: skip
    if carried < load.learners:
        add(Finding(
            "too_small", True, "The site is too small for the deadline",
            f"{load.learners:,} learners need {workers_needed} PHP workers, which is {pods_needed} pods. "
            f"{site.pods_max} pods carry about {carried:,} learners.",
        ))  # fmt: skip
    if pool:
        for finding in config_findings(cfg, pool.mode, cron_pooled, pooler.ignore_startup):
            add(finding)
        held = load.page_ms if pool.mode == "session" else load.database_ms
        need = up(load.pages_per_second * held / 1000 / BUSY_TARGET)
        have = pool.size * pooler.pods
        if web_pooled and need > have:
            add(Finding(
                "pool_queue", True, "Pages will wait in PgBouncer",
                f"With pool_mode = {pool.mode} a page holds a connection for {held:g} ms. This load needs {need} "
                f"connections, and the pools give {have}.",
            ))  # fmt: skip
        clients = my_clients + sum(row.clients for row in rows)
        room = pooler.max_client_conn * max(1, pooler.pods - 1)
        if clients > room:
            add(Finding(
                "pooler_clients", True, "PgBouncer runs out of client connections",
                f"All sites behind it can open {clients}. With one PgBouncer pod down, max_client_conn leaves {room}.",
            ))  # fmt: skip
        if not pooler.pods_found:
            add(Finding(
                "pooler_pods", False, "PgBouncer pods assumed: 1",
                "sites.yaml has no Deployment whose name starts with pgbouncer. Each pod has its own pools, so the "
                "real number multiplies.",
            ))  # fmt: skip
    if memory > r.memory_limit_mb:
        add(Finding(
            "memory", True, f"{server.instance_class} has too little memory for {server.max_connections} connections",
            f"{server.max_connections} x ({CONNECTION_MB} + {server.work_mem_mb:g}) MB plus shared_buffers is "
            f"{memory:,} MB. {MEMORY_SHARE:.0%} of the instance is {r.memory_limit_mb:,} MB.",
        ))  # fmt: skip
    if r.everyone_ceiling > usable >= total:
        add(Finding(
            "all_at_once", False, "Not covered: every site at its limit in the same hour",
            f"That would need {r.everyone_ceiling} of {usable} connections. The verdict counts the other sites at "
            "their smallest size.",
        ))  # fmt: skip
    if site.workers_assumed:
        add(Finding(
            "workers", False, f"pm.max_children assumed: {site.workers}",
            "No ConfigMap mounted by this site sets it, so the default of the PHP image is used.",
        ))  # fmt: skip
    if elsewhere:
        add(Finding(
            "elsewhere", False, f"{len(elsewhere)} site(s) not counted",
            f"They use another database server: {', '.join(elsewhere[:8])}.",
        ))  # fmt: skip
    return r
