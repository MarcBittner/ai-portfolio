"""MCP server, so a coding agent can run the same checks: python -m docgate.mcp_server"""

from mcp.server.fastmcp import FastMCP

from docgate.evaluate import recommend, release_check, route
from docgate.methods import APPROACHES, RELEASES

mcp = FastMCP("doc-routing-release-gate")


@mcp.tool()
def route_document(text: str, approach: str = "model") -> dict:
    """Redact, screen and route one document."""
    if approach not in APPROACHES:
        raise ValueError(f"approach must be one of {sorted(APPROACHES)}")
    return route(text[:4000], APPROACHES[approach][1])


@mcp.tool()
def compare_approaches(min_accuracy: float = 0.85, max_p95_ms: float = 50, max_cost: float = 0.05) -> dict:
    """Score every approach on the test set against a client's limits."""
    return recommend(min_accuracy, max_p95_ms, max_cost, True)


@mcp.tool()
def check_release(candidate: str) -> dict:
    """Pass or block a proposed change against what is in production."""
    if candidate not in RELEASES:
        raise ValueError(f"candidate must be one of {sorted(RELEASES)}")
    return release_check(candidate)


if __name__ == "__main__":
    mcp.run()
