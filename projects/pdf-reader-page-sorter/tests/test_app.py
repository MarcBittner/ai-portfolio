import json
import sys
from pathlib import Path

import botocore.session
import pytest
from botocore.validate import ParamValidator
from fastapi.testclient import TestClient

from pagesorter import api, requests, run

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "tools"))
client = TestClient(api.app)


def test_the_committed_page_data_is_what_pdfplumber_reads_from_the_files():
    from extract import read_folder

    sets = (("papers", "src/pagesorter/data/pages.json"), ("papers-practice", "tools/pages_practice.json"))
    for folder, stored in sets:
        fresh = json.loads(json.dumps(read_folder(ROOT / folder)))
        kept = json.loads((ROOT / stored).read_text())
        for name, pages in fresh.items():
            for page, old in zip(pages, kept[name], strict=True):
                for image, was in zip(page["images"], old["images"], strict=True):
                    # a JPEG decodes a shade differently from one machine to the next
                    if image["ink"] is not None:
                        assert abs(image["ink"] - was["ink"]) <= 4
                        image["ink"] = was["ink"]
        assert fresh == kept


def operation():
    return botocore.session.get_session().get_service_model("bedrock-agent").operation_model("CreateDataSource")


@pytest.mark.parametrize("mode", run.MODES)
def test_both_requests_pass_the_parameter_check_of_botocore(mode):
    built = requests.build(mode)
    assert len(built["create_data_source_requests"]) == 2
    for request in built["create_data_source_requests"]:
        report = ParamValidator().validate(request, operation().input_shape)
        assert not report.has_errors(), report.generate_report()
    parsing = built["create_data_source_requests"][1]["vectorIngestionConfiguration"]["parsingConfiguration"]
    strategy = operation().input_shape.members["vectorIngestionConfiguration"].members["parsingConfiguration"]
    assert parsing["parsingStrategy"] in strategy.members["parsingStrategy"].enum


def test_the_parameter_check_does_catch_a_wrong_field():
    request = requests.build("pages")["create_data_source_requests"][0] | {"parser": "x"}
    assert ParamValidator().validate(request, operation().input_shape).has_errors()


def test_a_paper_whose_pages_all_go_to_a_person_is_in_no_folder():
    files = requests.build("documents")["files"]
    names = files["ai-reader/"] + files["free-reader/"]
    assert len(names) == len(set(names)) == 19 and "amendment-04.pdf" not in names


def test_routes():
    assert client.get("/health").status_code == 200
    assert "Sort these pages" in client.get("/").text
    assert client.get("/api/run?mode=documents").json()["sent"] == run.run("documents")["sent"]
    assert client.get("/api/run?mode=other").status_code == 422
    assert client.get("/api/requests?mode=free").status_code == 422
    assert "attachment" in client.get("/api/requests?mode=pages").headers["content-disposition"]
    assert client.get("/tiles/agreement-01-p1.webp").status_code == 200
    page = client.get("/decision")
    assert "width=device-width" in page.text and "<td>21 of 60</td>" in page.text and "|" not in page.text


def test_the_decision_paper_quotes_the_numbers_of_the_run():
    paper = (ROOT / "docs/adr-0001.md").read_text()
    for mode in run.MODES:
        r = run.run(mode)
        row = f"| {r['sent']} of 60 | ${r['at_million']:,} | {r['missing']} | {r['wrong']} | {r['person']} |"
        assert row in paper, row
