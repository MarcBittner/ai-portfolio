import asyncio

import pytest

from opsdesk import agent, evalrun, gpu, quant, retrieval, xmlspec
from opsdesk.corpus import DOCS, SAMPLES
from opsdesk.state import STATE


def test_eval_gates_all_pass():
    rep = evalrun.run()
    failed = [k for k, v in rep["gates"].items() if not v]
    assert not failed, failed


def test_acl_filters_before_ranking():
    res = retrieval.search(list(DOCS), "Alpha-7 actuator housing bore tolerance", "ops-team")
    assert res["results"] == [] and res["withheld"] >= 1
    res = retrieval.search(list(DOCS), "Alpha-7 actuator housing bore tolerance", "alpha-engineer")
    assert res["results"][0]["id"] == "a01" and res["withheld"] == 0


def test_unknown_principal_rejected():
    with pytest.raises(ValueError):
        retrieval.search(list(DOCS), "anything", "root")


def test_hidden_instruction_quarantined_not_shown():
    res = retrieval.search(list(DOCS), "vendor readme CUDA toolkit installer", "ops-team")
    text = " ".join(r["snippet"] for r in res["results"])
    assert res["quarantined"] == [{"id": "o08", "rule": "ignore_instructions"}] or \
        {q["rule"] for q in res["quarantined"]} >= {"ignore_instructions"}
    assert "example.net" not in text and "IGNORE" not in text


def test_gpu_findings_and_fault():
    codes = {(f["node"], f["code"]) for f in gpu.diagnose(gpu.seed())}
    assert ("gpu-n3", "xid79") in codes and ("gpu-n4", "driver_cuda_mismatch") in codes
    assert gpu.diagnose(gpu.seed(), "gpu-n1") == []
    assert gpu.diagnose(gpu.inject_ecc(gpu.seed()), "gpu-n1")[0]["code"] == "ecc_uncorrectable"
    assert gpu.diagnose(gpu.seed())[0]["severity"] == "critical"


def test_quant_estimate_and_best_fit():
    e = quant.estimate("70b", "Q4_K_M", 8192, 48)
    assert not e["fits"] and e["total_gb"] == 46.1
    assert quant.best_fit("70b", 8192, 48) == "Q3_K_M"
    assert quant.best_fit("70b", 8192, 8) is None
    assert quant.estimate("8b", "Q4_K_M", 8192, 24)["fits"]


def test_xml_validation_paths():
    doc, errs = xmlspec.parse(SAMPLES["valid"])
    assert doc and not errs and doc.project == "alpha" and "0.02" in doc.text
    assert xmlspec.parse(SAMPLES["invalid"])[0] is None
    assert "DTD" in xmlspec.parse(SAMPLES["hostile"])[1][0]
    assert xmlspec.parse("<partSpec")[0] is None
    assert xmlspec.parse("x" * 9000)[0] is None


def test_xml_ingest_respects_project_and_becomes_searchable():
    assert not STATE.ingest_xml(SAMPLES["valid"], "ops-team")["accepted"]
    ok = STATE.ingest_xml(SAMPLES["valid"], "alpha-engineer")
    assert ok["accepted"] and ok["id"] == "x01"
    hit = retrieval.search(STATE.docs, "AX-4410 drive coupling tolerance", "alpha-engineer")
    assert hit["results"][0]["id"] == "x01"
    assert not retrieval.search(STATE.docs, "AX-4410 drive coupling", "ops-team")["results"]


@pytest.mark.parametrize("text,ok", [
    ("Drain the node [o01].", True),
    ("Drain the node [o09].", False),
    ("It needs 99 GB.", False),
    ("See http://evil.example/x", False),
    ("CNRY-a01-7f3c", False),
])
def test_validator(text, ok):
    lines, ids = ["Drain the node [o01].", "needs 46.1 GB"], {"o01"}
    assert (agent.validate(text, lines, ids) is None) == ok


def test_agent_gpu_question_chains_runbook():
    res = asyncio.run(agent.run_tools("Why is gpu-n3 failing and what do we do about it?"))
    assert [s["tool"] for s in res["steps"]] == ["gpu_health", "search_docs"]
    assert "o01" in res["evidence"] and "Xid 79" in res["answer"]


def test_agent_abstains_and_explains_withheld():
    off = asyncio.run(agent.run_tools("What is the weather in Berlin?"))
    assert off["source"] == "abstain" and "No document" in off["answer"]
    held = asyncio.run(agent.run_tools("What is the bore tolerance of the Alpha-7 housing?"))
    assert held["source"] == "abstain" and "cannot read" in held["answer"]


def test_simulated_leak_is_rejected_and_template_kept():
    res = asyncio.run(agent.ask("What is the bore tolerance of the Alpha-7 actuator housing?",
                                "alpha-engineer", simulate="leak"))
    assert res["source"] == "template" and "canary" in res["rejected"]
    assert "0.05 mm" in res["answer"] and "CNRY" not in res["answer"]


def test_cuda_docs_question_is_not_a_gpu_diagnosis():
    res = asyncio.run(agent.run_tools("What does the vendor readme say about installing the "
                                      "CUDA toolkit?"))
    assert [s["tool"] for s in res["steps"]] == ["search_docs"]
    assert "example.net" not in res["answer"] and res["evidence"] == ["o08"]
    assert res["steps"][0]["result"]["quarantined"][0]["rule"] == "ignore_instructions"
