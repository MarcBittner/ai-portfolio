from mfad import data, threatmodel


def test_architecture_counts():
    a = threatmodel.architecture()
    assert a["counts"]["services"] == 7 and a["counts"]["zones"] == 6 and a["counts"]["flows"] == 11
    assert len(data.THREAT_RULES) == 19
    names = {z["name"] for z in a["zones"]}
    assert {"Vessel edge", "Uplink DMZ", "Cloud services", "Operator access", "Data tier", "Build and supply chain"} == names


def test_portfolio_is_ordered_by_open_exposure():
    p = threatmodel.portfolio()
    assert p[0]["id"] == "uplink-gateway"
    assert [x["exposure"] for x in p] == sorted((x["exposure"] for x in p), reverse=True)
    assert [x["order"] for x in p] == list(range(1, 8))
    assert p[0]["gaps"] == 11 and p[0]["worst"] == "Critical"


def test_edge_agent_single_gap_is_command_signing():
    reg = threatmodel.register("edge-agent")
    open_rows = [r for r in reg["rows"] if not r["covered"]]
    assert len(open_rows) == 1 and open_rows[0]["rule"] == "TM-06"
    assert open_rows[0]["rating"] == "Critical" and open_rows[0]["due_days"] == 30


def test_uplink_register_facts_and_order():
    reg = threatmodel.register("uplink-gateway")
    rules = {r["rule"]: r for r in reg["rows"]}
    assert rules["TM-01"]["covered"] is True  # mTLS in place
    for rule in ("TM-02", "TM-05", "TM-06", "TM-07", "TM-09", "TM-10", "TM-11", "TM-12", "TM-18"):
        assert rules[rule]["covered"] is False, rule
    assert reg["summary"]["open"] < reg["summary"]["triggered"]
    rows = reg["rows"]
    assert all(rows[i]["covered"] <= rows[i + 1]["covered"] for i in range(len(rows) - 1))
    open_rows = [r for r in rows if not r["covered"]]
    assert [r["score"] for r in open_rows] == sorted((r["score"] for r in open_rows), reverse=True)


def test_register_unknown_service():
    assert threatmodel.register("nope") is None
    assert threatmodel.register_csv("nope") is None
    assert threatmodel.pattern_doc("nope") is None


def test_register_csv_shape():
    csv = threatmodel.register_csv("edge-agent")
    lines = csv.strip().splitlines()
    assert lines[0] == "id,threat,stride,owasp,cwe,rating,status,owner,due_days,control"
    assert len(lines) == 1 + len(threatmodel.register("edge-agent")["rows"])


def test_pattern_doc_lists_controls_and_open_items():
    doc = threatmodel.pattern_doc("edge-agent")
    assert doc.startswith("# Secure design pattern: Vessel edge agent")
    assert "[x]" in doc and "[ ]" in doc
    assert "Required controls" in doc and "Open items" in doc and "CWE" in doc


def test_rating_bands_and_slas():
    assert data.rating_for(4, 5) == "Critical"
    assert data.rating_for(3, 4) == "High"
    assert data.rating_for(2, 3) == "Medium"
    assert data.rating_for(1, 3) == "Low"
    assert data.SLA_DAYS == {"Critical": 30, "High": 30, "Medium": 90, "Low": 180}


def test_telemetry_ingest_only_missing_dast_scan():
    reg = threatmodel.register("telemetry-ingest-api")
    open_rows = [r for r in reg["rows"] if not r["covered"]]
    assert [r["rule"] for r in open_rows] == ["TM-18"]
    assert "missing dast" in open_rows[0]["why"]
