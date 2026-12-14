from sead import pipeline


def ids(text):
    return {f["id"] for f in pipeline.scan(text)["findings"]}


def test_bad_sample_blocks_with_expected_findings():
    r = pipeline.scan(pipeline.SAMPLE_BAD)
    assert r["verdict"] == "BLOCK"
    assert {"WF-PERMS", "WF-PIN", "WF-PPE", "WF-INJECT", "WF-CURLSH", "WF-LONGKEY", "WF-SCAN"} <= ids(pipeline.SAMPLE_BAD)
    assert r["findings"][0]["severity"] == "Critical"


def test_good_sample_passes():
    r = pipeline.scan(pipeline.SAMPLE_GOOD)
    assert r["verdict"] == "PASS" and r["findings"] == []


def test_first_party_tag_is_low_third_party_high():
    wf = "on: push\npermissions:\n  contents: read\njobs:\n  a:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n      - uses: acme/tool@v1\n      - run: trivy fs .\n"
    sev = {f["title"].split(" ")[0]: f["severity"] for f in pipeline.scan(wf)["findings"] if f["id"] == "WF-PIN"}
    assert sev == {"actions/checkout@v4": "Low", "acme/tool@v1": "High"}


def test_self_hosted_runner_on_pull_request():
    wf = "on: pull_request\npermissions: {contents: read}\njobs:\n  a:\n    runs-on: [self-hosted, linux]\n    steps:\n      - run: semgrep scan\n"
    assert "WF-RUNNER" in ids(wf)


def test_invalid_input():
    assert not pipeline.scan("jobs: [")["ok"]
    assert not pipeline.scan("name: nothing here")["ok"]
