"""The states of the sample release that are compared with real Terraform."""

from modulegate import plan, release, sample


def undo(text: str) -> str:
    """Swaps from and to in every moved block, last block first."""
    moves = plan.Module({"m.tf": text}).moved
    return release.moved_text([plan.Move(m.target, m.source) for m in moves])


def scenarios():
    """Yields (scenario, workspace, module files, previous module files, workspace file, state)."""
    s = sample.load()
    current, candidate = s["current"], s["candidate"]
    fix = release.check(current, candidate, "3.2.0", "3.3.0", s["workspaces"])["fix"]
    moved = {**candidate, "moved.tf": fix["module"]}
    back = {**current, "moved.tf": undo(fix["module"])}
    described = {**moved, "main.tf": moved["main.tf"].replace('"Postgres clients"', '"Clients of Postgres"')}
    dropped = {**moved, "main.tf": "\n".join(
        x for x in moved["main.tf"].split("\n") if "storage_encrypted " not in x and "deletion_protection " not in x)}
    for w in s["workspaces"]:
        name, call = w["name"], w["main"]
        root = plan.Root(call)
        state = plan.read_state(w["state"], root.name)
        own = fix["workspaces"].get(name, "")
        after = release.state_after(
            plan.plan(plan.Module(moved), plan.Module(current), plan.Root(call + "\n" + own), state))
        own_back = "".join(
            "moved {{\n  from = {1}\n  to   = {0}\n}}\n".format(*(x.split("= ")[1] for x in b.split("\n")[1:3]))
            for b in own.split("\n\n") if b.strip())
        yield "today", name, current, current, call, state
        yield "as_written", name, candidate, current, call, state
        yield "module_moves_only", name, moved, current, call, state
        yield "all_moves", name, moved, current, call + "\n" + own, state
        yield "pinned_back", name, current, moved, call, after
        yield "backed_out", name, back, moved, call + "\n" + own_back, after
        yield "group_described_again", name, described, current, call + "\n" + own, state
        yield "arguments_dropped", name, dropped, current, call + "\n" + own, state
