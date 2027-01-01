import base64

from fastapi.testclient import TestClient
from helpers import STATIC

from silentsensor.app import app
from silentsensor.ed25519 import verify

client = TestClient(app)
BUILDS = STATIC / "builds"


def test_health_and_page():
    assert client.get("/health").status_code == 200
    page = client.get("/")
    assert "Does this software still land safely?" in page.text
    assert "wasm-unsafe-eval" in page.headers["content-security-policy"]


def test_compiled_files_are_sent_as_webassembly():
    response = client.get("/static/builds/wait-200.wasm")
    assert response.headers["content-type"] == "application/wasm"
    assert response.content == (BUILDS / "wait-200.wasm").read_bytes()


def test_the_server_checks_a_signature_for_an_older_browser():
    text = (BUILDS / "release.json").read_text()
    signature = (BUILDS / "release.sig").read_text().strip()
    ask = lambda t, s: client.post("/api/check-signature", json={"list_text": t, "signature": s})
    assert ask(text, signature).json() == {"valid": True}
    assert ask(text.replace('"list": 2', '"list": 3'), signature).json() == {"valid": False}
    assert ask(text, base64.b64encode(bytes(64)).decode()).json() == {"valid": False}
    assert ask(text, "not base64 !").status_code == 422
    assert ask("x" * 5000, signature).status_code == 422


def test_rfc_8032_vector():
    key = bytes.fromhex("3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c")
    signature = bytes.fromhex(
        "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da"
        "085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00"
    )
    assert verify(key, signature, bytes.fromhex("72"))
    assert not verify(key, signature, bytes.fromhex("73"))
