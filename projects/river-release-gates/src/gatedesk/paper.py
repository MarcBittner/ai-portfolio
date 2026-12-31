"""The release paper for the change control board, written from one run's own results."""


def cell(text: str) -> str:
    return text.replace("|", "/").replace("\n", " ")


def release_paper(run: dict, earlier: dict | None) -> str:
    lines = [
        f"# Release paper for the change control board: run {run['id']}",
        "",
        "Made-up river gauge sandbox service. Nothing was deployed: this paper asks for approval.",
        "",
        f"- Run at: {run['at']}",
        f"- Service tree (SHA-256): `{run['tree_sha256']}`",
        f"- Gates passed: {sum(g['passed'] for g in run['gates'])} of {len(run['gates'])}, in {run['seconds']} s",
        "",
        "## Gate results",
        "",
        "| Gate | Result | Measured | Rule | Evidence |",
        "|---|---|---|---|---|",
    ]
    lines += [f"| {g['name']} | {'pass' if g['passed'] else 'STOP'} | {cell(g['measured'])} | {cell(g['policy'])} |"
              f" {cell(g['source'])} |" for g in run["gates"]]
    lines += ["", "## Stopped and repaired before this run", ""]
    if earlier:
        stopped = [(g, f) for g in earlier["gates"] for f in g["findings"]]
        lines += [f"Run {earlier['id']} was stopped:"] + [
            f"- {g['name']}: `{f['file']}:{f['line']}` {f['message']}" for g, f in stopped[:20]]
    else:
        lines += ["No earlier stopped run belongs to this paper."]
    lines += ["", "## Changes against the last released tree", "", "```diff", run["diff"] or "(no change)", "```"]
    lines += [
        "", "## Release and rollback",
        "",
        "1. Deploy the image by digest to development, then staging (UAT).",
        "2. After the board approves, deploy to production from the protected branch.",
        "3. ECS keeps 100 % of tasks healthy while new ones start (no downtime).",
        "4. The deployment circuit breaker rolls back to the last task definition if new tasks stay unhealthy.",
        "5. Database changes in this release: none.",
        "",
        "## Evidence in full",
        "",
    ]
    for gate in run["gates"]:
        lines += [f"### {gate['name']}", "", "```", gate["raw"][:3000].rstrip(), "```", ""]
    lines += ["## Board decision", "", "| Role | Name | Approve / reject | Date |", "|---|---|---|---|",
              "| Release manager | | | |", "| Security reviewer | | | |", "| Technical lead | | | |", ""]
    return "\n".join(lines)
