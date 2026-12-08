from bioalert import evaluate, llm, pipeline
from bioalert.data import ITEMS

REC = pipeline.run([dict(zip(("id", "kind", "source", "published", "text"), t, strict=True)) for t in ITEMS])


def test_point_in_time_alias_valid_before_rename():
    r = pipeline.resolve("Halcyon Biosciences (HLCN) reported a hold.", "2026-02-12T00:00Z")
    assert r["entity"] == "ent-veridian" and r["flags"] == []


def test_old_name_after_rename_is_flagged_not_dropped():
    r = pipeline.resolve("Halcyon Biosciences study update.", "2026-04-20T00:00Z")
    assert r["entity"] == "ent-veridian" and r["flags"] == ["stale_alias"]


def test_acquired_name_follows_the_acquirer_after_the_date():
    before = pipeline.resolve("Palisade Genetics dosed a patient.", "2026-05-01T00:00Z")
    after = pipeline.resolve("Palisade Genetics dosed a patient.", "2026-06-01T00:00Z")
    assert before["entity"] == "ent-palisade" and after["entity"] == "ent-norwick"


def test_shared_alias_abstains():
    r = pipeline.resolve("Calder announced an offering.", "2026-03-30T00:00Z")
    assert r["status"] == "ambiguous" and r["entity"] is None and len(r["candidates"]) == 2


def test_specific_name_beats_shared_alias():
    assert pipeline.resolve("Calder Biologics (CLDB) priced.", "2026-05-04T00:00Z")["entity"] == "ent-calder-logics"


def test_unknown_company_is_unresolved():
    assert pipeline.resolve("Zeta Labs raised money.", "2026-05-04T00:00Z")["status"] == "unresolved"


def test_subject_is_first_named_company():
    rec = REC["pr-orrin-license"]
    assert rec["ticker"] == "ORRN" and rec["mentions"] == ["Tessel Immunology"]


def test_every_extraction_span_reads_back():
    for rec in REC.values():
        for f in rec["extractions"]:
            raw = "".join(rec["text"][f["start"]:f["end"]].split()).lower()
            assert f["value"].replace(" ", "").lower() in raw or f["field"] in ("outcome", "indication")


def test_phase3_fields():
    got = {f["field"]: f["value"] for f in REC["pr-veridian-p3"]["extractions"]}
    assert got["phase"] == "Phase 3" and got["n"] == "412" and got["p_value"] == "p=0.003" and got["outcome"] == "met"
    assert got["drug"] == "VRX-204" and REC["pr-veridian-p3"]["severity"] == "high"


def test_missed_endpoint_is_critical():
    assert REC["pr-norwick-p2-miss"]["severity"] == "critical"


def test_duplicate_filing_folds_into_press_release():
    assert REC["sec-veridian-8k-p3"]["duplicate_of"] == "pr-veridian-p3"
    assert REC["pr-veridian-p3"]["duplicates"] == ["sec-veridian-8k-p3"]
    assert REC["pr-mirabel-approved"]["duplicate_of"] is None


def test_transcript_quotes_carry_speaker_and_time():
    q = REC["call-tessel-q1"]["quotes"]
    assert [x["time"] for x in q] == ["00:07:42", "00:15:05"] and q[0]["role"] == "CFO"
    assert REC["call-tessel-q1"]["severity"] == "high"


def test_unmatched_text_is_other_and_needs_review():
    assert REC["pr-mirabel-site"]["event"] == "other" and "needs_review" in REC["pr-mirabel-site"]["flags"]


def test_grounding_and_type_checks():
    assert llm.grounded("Met its endpoint (n=412).", "n=412")
    assert not llm.grounded("Reached 500 patients.", "n=412")
    assert llm.one_type("financing.") == "financing" and llm.one_type("banana") is None


def test_eval_gate_passes():
    out = evaluate.run_eval()
    assert out["gate"], out["metrics"]
    assert out["classes"]["trial_result"]["recall"] < 1.0
