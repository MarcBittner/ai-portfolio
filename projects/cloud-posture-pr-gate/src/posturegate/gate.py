"""Run every rule over a change, build fixes, and prove each fix on a re-scan."""

import difflib

from .blocks import Block, ParseError, parse
from .rules import RULES, Context, Finding, statements


def scan(files: dict[str, str], usage: dict | None = None) -> list[Finding]:
    ctx = Context(parse(files), usage or {})
    out = []
    for block in ctx.blocks:
        for r in RULES:
            if r.check(block, ctx):
                text, needs = r.fix(block, ctx)
                out.append(Finding(r.id, r.title, r.severity, block.address, block.path,
                                   r.why, r.soc2, r.gdpr, diff(block, text), needs))
    return out


def diff(block: Block, new: str) -> str:
    lines = difflib.unified_diff(block.text.splitlines(), new.splitlines(),
                                 f"a/{block.path}", f"b/{block.path}", lineterm="", n=2)
    return "\n".join(lines)


def replace(files: dict[str, str], block: Block, new: str) -> dict[str, str]:
    source = files[block.path]
    if block.path.endswith(".tf"):
        # Blocks are read from comment-free text, so rebuild the file from them.
        source = "\n\n".join(b.text for b in parse(files) if b.path == block.path)
    return {**files, block.path: source.replace(block.text, new, 1)}


def apply_fixes(files: dict[str, str], usage: dict | None = None) -> dict[str, str]:
    """Apply one fix at a time, re-reading the files after each."""
    usage = usage or {}
    done: set[tuple[str, str]] = set()
    while True:
        ctx = Context(parse(files), usage)
        step = next(
            ((b, r) for b in ctx.blocks for r in RULES
             if (r.id, b.address) not in done and r.check(b, ctx)),
            None,
        )
        if not step:
            return files
        block, found = step
        done.add((found.id, block.address))
        text, _ = found.fix(block, ctx)
        if text != block.text:
            files = replace(files, block, text)


def check_proposal(files: dict[str, str], address: str, rule: str, proposal: str,
                   usage: dict | None = None) -> tuple[bool, str]:
    """A proposed block is accepted only if the re-scan proves it."""
    blocks = parse(files)
    target = next((b for b in blocks if b.address == address), None)
    if target is None:
        return False, "unknown resource"
    before = {(f.rule, f.address) for f in scan(files, usage)}
    patched = replace(files, target, proposal.strip("\n"))
    try:
        after_blocks = parse(patched)
        after = {(f.rule, f.address) for f in scan(patched, usage)}
    except (ParseError, AttributeError, TypeError, ValueError):
        return False, "the proposal does not parse"
    if {b.address for b in blocks} - {b.address for b in after_blocks}:
        return False, "it deletes or renames a resource"
    if (rule, address) in after:
        return False, "the finding is still there on re-scan"
    if after - before:
        return False, "it introduces a new finding: " + ", ".join(
            sorted(r for r, _ in after - before))
    if rule == "IAM-WIDE" and usage and address in usage:
        new = next(b for b in after_blocks if b.address == address)
        extra = _granted(new) - set(usage[address]["actions"])
        if extra:
            return False, "it grants actions the role never used: " + ", ".join(
                sorted(extra)[:3])
    return True, "re-scan clean for this finding, nothing new, nothing removed"


def _granted(block: Block) -> set[str]:
    found = statements(block) or []
    out: set[str] = set()
    for s in found:
        a = s.get("Action", [])
        out |= set(a if isinstance(a, list) else [a])
    return out


def verdict(findings: list[Finding]) -> str:
    return "fail" if any(f.severity in ("critical", "high") for f in findings) else "pass"
