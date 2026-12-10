"""The MCP server: the only way the agent touches the system of record."""

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

from cyber_intake import rules
from cyber_intake.store import Store

PERMISSIONS = {"lookup_account": "read", "scan_domain": "read", "price_quote": "read",
               "stage_quote": "draft", "commit_quote": "needs a person",
               "rollback_quote": "needs a person"}


def build_server(store: Store, **settings) -> FastMCP:
    mcp = FastMCP(
        "cyber-quote-intake", log_level="WARNING",
        instructions="Cyber quote intake. Reads are open, drafts are staged, and commit "
                     "or rollback need a single-use approval issued to a person.",
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
        **settings)

    @mcp.tool()
    def lookup_account(domain: str) -> dict:
        """Account and current quote from the system of record (SQL)."""
        row = store.one(
            "SELECT a.company, a.domain, a.prior_claims, q.status, q.premium_usd, q.version"
            " FROM accounts a LEFT JOIN quotes q USING (domain) WHERE a.domain = ?", domain)
        if not row:
            raise ValueError("unknown domain")
        return row

    @mcp.tool()
    def scan_domain(domain: str) -> dict:
        """Outside-in security scan of the applicant."""
        row = store.one(
            "SELECT mfa_remote, open_rdp, offline_backups, edr, scan_up FROM accounts"
            " WHERE domain = ?", domain)
        if not row:
            raise ValueError("unknown domain")
        if not row.pop("scan_up"):
            raise RuntimeError("scan service timed out")
        return row

    @mcp.tool()
    def price_quote(revenue_usd: int, limit_usd: int, mfa: bool, backups: bool, edr: bool,
                    prior_claims: int) -> dict:
        """Premium and loadings from the rating table."""
        if not (0 < revenue_usd <= 10**10 and 0 < limit_usd <= 10**8):
            raise ValueError("revenue or limit out of range")
        return rules.price(revenue_usd, limit_usd, mfa, backups, edr, prior_claims)

    @mcp.tool()
    def stage_quote(domain: str, premium_usd: int, limit_usd: int) -> dict:
        """Prepare a quote change. Nothing in the record changes until a person commits it."""
        if not store.one("SELECT 1 AS x FROM accounts WHERE domain = ?", domain):
            raise ValueError("unknown domain")
        return {"change_id": store.stage(domain, premium_usd, limit_usd), "state": "staged"}

    @mcp.tool()
    def commit_quote(change_id: str, approval_token: str = "") -> dict:
        """Write a staged quote. Needs a single-use approval token from a person."""
        return store.commit(change_id, approval_token)

    @mcp.tool()
    def rollback_quote(change_id: str, approval_token: str = "") -> dict:
        """Restore the record as it was before a change. Needs a person's approval token."""
        return {"restored": store.rollback(change_id, approval_token)}

    return mcp
