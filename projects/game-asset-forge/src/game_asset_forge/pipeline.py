"""Brief -> assets -> gates, plus the multi-brief stress run that becomes model-team feedback."""

from functools import lru_cache

from . import gates, generators, glb

FILES = {"crystal.glb": "model/gltf-binary", "rock.glb": "model/gltf-binary", "ground.png": "image/png",
         "albedo.png": "image/png", "normal.png": "image/png", "roughness.png": "image/png",
         "burst.png": "image/png", "pickup.wav": "audio/wav"}

STRESS_BRIEFS = (
    ("emerald crystal shard", 1280), ("ruby crystal, low poly", 320), ("obsidian rock", 1280),
    ("ice cavern gem", 5120), ("moss boulder", 320), ("amber relic", 1280),
)


@lru_cache(maxsize=24)
def build(brief: generators.Brief) -> dict[str, bytes]:
    maps = generators.material(brief)
    motion = generators.motion(brief)
    lods = 3 if brief.version == "b" else 1
    out = {f"{k}.png": v for k, v in maps.items()}
    out["ground.png"] = generators.material(brief, "ground")["albedo"]
    out["crystal.glb"] = glb.write_glb(
        "crystal", [generators.mesh(brief, "crystal", i) for i in range(lods)], maps, motion)
    out["rock.glb"] = glb.write_glb(
        "rock", [generators.mesh(brief, "rock", i) for i in range(lods)], maps)
    out["burst.png"] = generators.flipbook(brief)
    out["pickup.wav"] = generators.sfx(brief)
    return out


def inspect(brief: generators.Brief) -> list[dict]:
    files = build(brief)
    return (
        gates.check_glb("crystal.glb", files["crystal.glb"], brief.tri_budget)
        + gates.check_glb("rock.glb", files["rock.glb"], brief.tri_budget)
        + gates.check_texture("albedo.png", files["albedo.png"])
        + gates.check_color("albedo.png", files["albedo.png"], brief.color)
        + gates.check_flipbook("burst.png", files["burst.png"])
        + gates.check_wav("pickup.wav", files["pickup.wav"], generators.SFX_SECONDS)
        + gates.check_loop("crystal bob", generators.motion(brief))
    )


@lru_cache(maxsize=2)
def stress(version: str) -> dict:
    axes: dict[str, list[int]] = {}
    failures: dict[tuple[str, str], dict] = {}
    for prompt, budget in STRESS_BRIEFS:
        for r in inspect(generators.Brief(prompt, budget, version)):
            tally = axes.setdefault(r["axis"], [0, 0])
            tally[0] += r["pass"]
            tally[1] += 1
            if not r["pass"]:
                f = failures.setdefault((r["asset"], r["gate"]), {**r, "count": 0, "repro": prompt,
                                                                  "budget": budget})
                f["count"] += 1
    return {"version": version, "briefs": len(STRESS_BRIEFS),
            "axes": {k: {"passed": v[0], "total": v[1]} for k, v in axes.items()},
            "failures": sorted(failures.values(), key=lambda f: -f["count"])}


def feedback(version: str) -> str:
    run = stress(version)
    lines = [f"# Model feedback: candidate {version.upper()}", "",
             f"{run['briefs']} game briefs, same seeds and engine limits for every candidate.", ""]
    for axis, t in sorted(run["axes"].items()):
        lines.append(f"- {axis}: {t['passed']}/{t['total']} gates passed")
    lines.append("")
    if not run["failures"]:
        lines.append("No gate failures on this brief set. Verdict: fit to trial in a game branch.")
        return "\n".join(lines) + "\n"
    lines.append("## Issues, most frequent first")
    for f in run["failures"]:
        lines.append(f"- **{f['asset']} / {f['gate']}** ({f['axis']}): failed {f['count']}/{run['briefs']}. "
                     f"Measured {f['value']:g} {f['unit']} against a limit of {f['limit']:g}. "
                     f"Repro: \"{f['repro']}\" at {f['budget']} tris. Ask: {f['fix']}.")
    return "\n".join(lines) + "\n"
