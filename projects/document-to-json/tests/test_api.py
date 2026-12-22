import io

import pytest
from pypdf import PdfWriter

from document_to_json.app import MAX_BATCH, create_app
from document_to_json.samples import SAMPLES


@pytest.fixture
def client():
    return create_app().test_client()


def pdf_with(text: str) -> bytes:
    rows = "".join(f"({line.replace('(', chr(92) + '(').replace(')', chr(92) + ')')}) Tj T* " for line in text.splitlines())
    stream = f"BT /F1 10 Tf 12 TL 40 760 Td {rows}ET".encode()
    objects = [
        b"<</Type/Catalog/Pages 2 0 R>>",
        b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
        b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Resources<</Font<</F1 4 0 R>>>>/Contents 5 0 R>>",
        b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
        b"<</Length %d>>stream\n%s\nendstream" % (len(stream), stream),
    ]
    out = io.BytesIO(b"%PDF-1.4\n")
    out.seek(0, io.SEEK_END)
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(out.tell())
        out.write(b"%d 0 obj %s endobj\n" % (number, body))
    xref = out.tell()
    out.write(b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1))
    out.write(b"".join(b"%010d 00000 n \n" % offset for offset in offsets))
    out.write(b"trailer<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % (len(objects) + 1, xref))
    return out.getvalue()


def test_pages_and_health(client):
    assert client.get("/health").json == {"status": "ok"}
    assert b"structured JSON" in client.get("/").data


def test_text_document(client):
    body = client.post("/api/v1/documents", json={"text": SAMPLES["Invoice"]}).json
    assert body["data"]["total"] == "294.84"
    assert body["source_lines"]["total"] == 11


def test_pdf_upload(client):
    upload = (io.BytesIO(pdf_with(SAMPLES["Invoice"])), "invoice.pdf")
    body = client.post("/api/v1/documents", data={"file": upload}).json
    assert (body["type"], body["status"]) == ("invoice", "ok"), body


def test_pdf_without_text_is_refused(client):
    writer, out = PdfWriter(), io.BytesIO()
    writer.add_blank_page(612, 792)
    writer.write(out)
    out.seek(0)
    response = client.post("/api/v1/documents", data={"file": (out, "scan.pdf")})
    assert response.status_code == 400
    assert "OCR" in response.json["error"]


@pytest.mark.parametrize("payload", [{}, {"text": ""}, {"text": 5}, {"text": "x" * 20_001}])
def test_bad_input(client, payload):
    assert client.post("/api/v1/documents", json=payload).status_code == 400


def test_not_a_pdf(client):
    response = client.post("/api/v1/documents", data={"file": (io.BytesIO(b"nope"), "a.pdf")})
    assert response.status_code == 400


def test_batch_keeps_going_past_a_bad_document(client):
    body = client.post("/api/v1/documents/batch", json={"documents": [SAMPLES["Receipt"], 7, "?"]}).json
    assert body["counts"] == {"ok": 1, "needs_review": 0, "rejected": 2}


def test_batch_limit(client):
    response = client.post("/api/v1/documents/batch", json={"documents": ["x"] * (MAX_BATCH + 1)})
    assert response.status_code == 400
