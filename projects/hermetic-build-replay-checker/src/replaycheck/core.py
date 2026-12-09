"""A toy hermetic build: five actions whose outputs are pure functions of what they read.

A build is recorded on one worker (inputs, toolchain digest, output digest per action), then replayed on a
fresh worker from the pinned inputs. Each scenario plants one real defect in the build definition or in the
replay environment; the checker has to find it and name the dimension that caused it.
"""

import hashlib
import json
from dataclasses import dataclass, field


def digest(*parts: object) -> str:
    return hashlib.sha256(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()


SOURCES = {
    "src/gmp_glue.c": "mpz wrappers v3",
    "src/flint_glue.c": "fmpz_poly wrappers v5",
    "src/kernel.c": "kernel inference rules v12",
    "include/gmp_stub.h": "gmp abi 6.3",
    "include/flint_config.h": "FLINT_BITS=64 v1",
    "proofs/lemma_17.in": "lemma 17 proof term",
}
TOOLS = {"cc": "gcc-13.1.0", "ld": "lld-17.0.6", "run": "prover-0.9"}


@dataclass(frozen=True)
class Action:
    name: str
    tool: str
    inputs: tuple[str, ...]
    flags: str = ""


ACTIONS = (
    Action("gmp_glue.o", "cc", ("src/gmp_glue.c", "include/gmp_stub.h"), "-O2"),
    Action("flint_glue.o", "cc", ("src/flint_glue.c", "include/flint_config.h"), "-O2"),
    Action("kernel.o", "cc", ("src/kernel.c", "include/flint_config.h", "include/gmp_stub.h"), "-O2"),
    Action("prover", "ld", ("gmp_glue.o", "flint_glue.o", "kernel.o"), "--no-undefined"),
    Action("proof.cert", "run", ("prover", "proofs/lemma_17.in"), "--check"),
)


@dataclass
class Worker:
    name: str
    clock: str
    build_dir: str
    listing: str = "sorted"
    tools: dict[str, str] = field(default_factory=lambda: dict(TOOLS))
    sources: dict[str, str] = field(default_factory=lambda: dict(SOURCES))


@dataclass(frozen=True)
class Defect:
    embeds_clock: str = ""
    embeds_path: str = ""
    listing_sensitive: str = ""


def content_of(payload: str) -> bytes:
    return (("ART:" + payload) * 4).encode()


def run_action(a: Action, w: Worker, made: dict[str, bytes], defect: Defect) -> bytes:
    ins = []
    for i in a.inputs:
        ins.append(digest("blob", made[i].hex()) if i in made else digest("src", w.sources[i]))
    if a.name == defect.listing_sensitive and w.listing == "reversed":
        ins.reverse()
    elif a.name != defect.listing_sensitive:
        ins = sorted(ins)
    extra = []
    if a.name == defect.embeds_clock:
        extra.append(w.clock)
    if a.name == defect.embeds_path:
        extra.append(w.build_dir)
    return content_of(digest(a.name, w.tools[a.tool], a.flags, ins, extra))


def build(w: Worker, defect: Defect) -> dict[str, bytes]:
    made: dict[str, bytes] = {}
    for a in ACTIONS:
        made[a.name] = run_action(a, w, made, defect)
    return made


def record(w: Worker, defect: Defect) -> dict:
    made = build(w, defect)
    steps = []
    for a in ACTIONS:
        steps.append({
            "action": a.name,
            "tool": a.tool,
            "tool_digest": digest("tool", TOOLS[a.tool]),
            "input_digests": {i: digest("blob", made[i].hex()) if i in made else digest("src", SOURCES[i])
                              for i in a.inputs},
            "output_digest": hashlib.sha256(made[a.name]).hexdigest(),
        })
    return {"worker": w.name, "steps": steps}


PROBES = (
    ("clock", "the build reads the wall clock (timestamp or __DATE__ baked into the output)",
     "set SOURCE_DATE_EPOCH from the pinned inputs and strip timestamps"),
    ("build_dir", "the output embeds the absolute build directory",
     "build in a fixed sandbox path or pass -ffile-prefix-map"),
    ("listing", "inputs are consumed in directory-listing order",
     "sort inputs explicitly before they reach the linker"),
)


def probe_cause(a: Action, w: Worker, made: dict[str, bytes], defect: Defect) -> dict | None:
    base = hashlib.sha256(run_action(a, w, made, defect)).hexdigest()
    variants = {
        "clock": Worker(w.name, w.clock + "+1", w.build_dir, w.listing, w.tools, w.sources),
        "build_dir": Worker(w.name, w.clock, w.build_dir + "-x", w.listing, w.tools, w.sources),
        "listing": Worker(w.name, w.clock, w.build_dir, "reversed" if w.listing == "sorted" else "sorted",
                          w.tools, w.sources),
    }
    for dim, why, fix in PROBES:
        if hashlib.sha256(run_action(a, variants[dim], made, defect)).hexdigest() != base:
            return {"cause": dim, "why": why, "fix": fix}
    return None


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    story: str
    expect: str
    defect: Defect = Defect()
    drift_tool: str = ""
    stale_cache: bool = False
    torn_cache: bool = False


SCENARIOS = (
    Scenario("clean", "Hermetic build", "Nothing planted. Every output must replay identically.", "none"),
    Scenario("timestamp", "Timestamp baked into an object",
             "kernel.o embeds the build time, so two correct builds never match.", "clock",
             Defect(embeds_clock="kernel.o")),
    Scenario("buildpath", "Build directory baked into an object",
             "flint_glue.o embeds the absolute path of the directory it was built in.", "build_dir",
             Defect(embeds_path="flint_glue.o")),
    Scenario("linkorder", "Link order follows the directory listing",
             "The linker reads objects in the order the worker's filesystem lists them.", "listing",
             Defect(listing_sensitive="prover")),
    Scenario("toolchain", "Replay worker has a different compiler",
             "The fresh worker resolved gcc by name and got 13.2.0; the recording used 13.1.0.", "toolchain",
             drift_tool="cc"),
    Scenario("stalecache", "Cache key leaves out a header",
             "include/flint_config.h was edited, but kernel.o's cache key covers only its .c file.", "stale_cache",
             stale_cache=True),
    Scenario("tornwrite", "Worker died mid-write",
             "The previous worker was killed while writing the prover into the cache; half the bytes landed.",
             "torn_write", torn_cache=True),
)
BY_ID = {s.id: s for s in SCENARIOS}


def replay(scenario_id: str) -> dict:
    s = BY_ID[scenario_id]
    a_w = Worker("worker-a", "2026-12-01T10:00Z", "/home/ci/build-4711")
    b_w = Worker("worker-b", "2026-12-09T17:42Z", "/w/9f3c", listing="reversed")
    if s.drift_tool:
        b_w.tools[s.drift_tool] = "gcc-13.2.0"
    manifest = record(a_w, s.defect)
    recorded = {x["action"]: x for x in manifest["steps"]}

    cache: dict[str, dict] = {}
    if s.stale_cache:
        old = dict(a_w.sources)
        old["include/flint_config.h"] = "FLINT_BITS=64 v0"
        old_made = build(Worker("old", a_w.clock, a_w.build_dir, tools=a_w.tools, sources=old), s.defect)
        a_k = ACTIONS[2]
        cache[digest("key", a_k.name, old[a_k.inputs[0]])] = {
            "content": old_made["kernel.o"],
            "input_digests": {i: digest("src", old[i]) for i in a_k.inputs}}
    if s.torn_cache:
        full = build(a_w, s.defect)["prover"]
        cache[digest("key", "prover")] = {"content": full[: len(full) // 2],
                                          "want": recorded["prover"]["output_digest"]}

    made: dict[str, bytes] = {}
    steps, first_bad = [], None
    for a in ACTIONS:
        rec = recorded[a.name]
        row = {"action": a.name, "recorded": rec["output_digest"][:12], "source": "built", "status": "identical",
               "cause": "", "why": "", "fix": ""}
        if b_w.tools[a.tool] != TOOLS[a.tool]:
            row.update(status="refused", cause="toolchain",
                       why=f"worker resolved {a.tool} to {b_w.tools[a.tool]}; the recording pins "
                           f"{TOOLS[a.tool]} (digest {rec['tool_digest'][:12]})",
                       fix="fetch the toolchain by content digest instead of resolving it by name")
        entry = cache.get(digest("key", a.name, SOURCES[a.inputs[0]])) if s.stale_cache and a.name == "kernel.o" \
            else cache.get(digest("key", a.name))
        if entry and not row["cause"]:
            row["source"] = "cache"
            now = {i: digest("blob", made[i].hex()) if i in made else digest("src", b_w.sources[i])
                   for i in a.inputs}
            if "want" in entry and hashlib.sha256(entry["content"]).hexdigest() != entry["want"]:
                row.update(status="rejected", cause="torn_write",
                           why=f"cache entry has {len(entry['content'])} bytes and a digest that does not "
                               "match its record: the writer died mid-write",
                           fix="write to a temp file, fsync, rename; verify the digest on every read")
                entry = None
            elif "input_digests" in entry and entry["input_digests"] != now:
                stale = [i for i in a.inputs if entry["input_digests"][i] != now[i]]
                row.update(status="stale", cause="stale_cache",
                           why=f"cache hit was built from a different {', '.join(stale)} than the pinned input",
                           fix="key the cache on the digest of every input, header and tool")
                made[a.name] = entry["content"]
                entry = None
            else:
                made[a.name] = entry["content"]
            if entry is None:
                made[a.name] = run_action(a, b_w, made, s.defect) if row["cause"] == "torn_write" \
                    else made[a.name]
        else:
            made[a.name] = run_action(a, b_w, made, s.defect)
        got = hashlib.sha256(made[a.name]).hexdigest()
        row["replayed"] = got[:12]
        if got != rec["output_digest"] and not row["cause"]:
            if all(made[i] == _recorded_blob(a_w, s, i) for i in a.inputs if i in made):
                found = probe_cause(a, b_w, made, s.defect)
                row.update(status="differs", **(found or {"cause": "unknown", "why": "no probe explains it",
                                                          "fix": "bisect the action"}))
            else:
                row.update(status="downstream", cause="", why="an input already differed", fix="")
        elif got != rec["output_digest"]:
            row["status"] = row["status"] if row["status"] != "identical" else "differs"
        if row["status"] not in ("identical",) and row["status"] != "downstream" and first_bad is None:
            first_bad = a.name
        steps.append(row)
    causes = [x["cause"] for x in steps if x["cause"]]
    return {
        "scenario": {"id": s.id, "title": s.title, "story": s.story},
        "recorded_on": a_w.name, "replayed_on": b_w.name,
        "steps": steps,
        "verdict": _verdict(steps, causes),
        "first_bad": first_bad,
        "causes": sorted(set(causes)),
    }


def _verdict(steps: list[dict], causes: list[str]) -> str:
    if not causes:
        return "REPLAYS IDENTICALLY"
    if causes == ["torn_write"] and all(x["replayed"] == x["recorded"] for x in steps):
        return "REPLAYS IDENTICALLY (torn cache entry discarded, one action rebuilt)"
    return "NOT REPRODUCIBLE"


def _recorded_blob(a_w: Worker, s: Scenario, name: str) -> bytes:
    return build(a_w, s.defect)[name]


def evaluate() -> dict:
    rows = []
    for s in SCENARIOS:
        r = replay(s.id)
        got = r["causes"][0] if r["causes"] else "none"
        rows.append({"scenario": s.id, "expected": s.expect, "found": got, "ok": got == s.expect,
                     "verdict": r["verdict"]})
    return {"rows": rows, "passed": sum(x["ok"] for x in rows), "total": len(rows)}
