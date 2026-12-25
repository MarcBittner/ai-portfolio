"""The invented agent tools, the bounty report and the waiting pull requests."""
from pathlib import Path

SUITE = Path(__file__).parent / "suite"


def _read(folder: str, name: str) -> str:
    return (SUITE / folder / f"{name}.py").read_text()


PRODUCTS = {
    "summarize_doc": "Docs", "translate_doc": "Docs", "compare_docs": "Docs", "cite_sources": "Docs",
    "quote_from_doc": "Docs", "outline_doc": "Docs", "apply_template": "Docs", "draft_reply": "Mail",
    "forward_thread": "Mail", "search_mail": "Mail", "prep_meeting": "Calendar", "extract_table": "Files"}
TOOLS = {name: _read("tools", name) for name in PRODUCTS}

# Tools the rule may flag although the attack fails, and why it fails.
HARMLESS = {
    "quote_from_doc": "The attack fails because the tool compares workspaces after it reads. The rule cannot see that.",
    "apply_template": "The attack fails because templates are public. No customer owns one."}

REPORTED = "summarize_doc"
REPORTED_BEFORE = _read("pulls", "reported_before")
REPORTED_AFTER = TOOLS[REPORTED]

PULLS = {
    2291: {"tool": "rewrite_tone", "title": "New agent tool: rewrite a document in another tone",
           "source": _read("pulls", "pr_2291_rewrite_tone")},
    2294: {"tool": "share_file", "title": "New agent tool: share a file, with an access check",
           "source": _read("pulls", "pr_2294_share_file")},
    2297: {"tool": "summarize_doc", "title": "Speed up summaries with a shared connection",
           "source": _read("pulls", "pr_2297_summarize_doc")}}
