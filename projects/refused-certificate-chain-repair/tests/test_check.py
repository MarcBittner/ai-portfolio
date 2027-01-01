import shlex
import subprocess

import pytest

from certrepair.check import Refused, check_pasted, check_sample

# sample id -> openssl error number, and the position in the chain (0 = server) marked broken
BROKEN = {
    "missing-middle": (20, 1),
    "expired": (10, 0),
    "wrong-name": (62, 0),
    "not-for-servers": (26, 0),
    "withdrawn": (23, 0),
}


def read(sets_dir, sample, state, *names):
    return "".join((sets_dir / sample / state / n).read_text() for n in names)


@pytest.mark.parametrize("sample", BROKEN)
def test_openssl_refuses_the_broken_set_and_marks_the_link(sets_dir, sample):
    result = check_sample(sets_dir, sample, repaired=False)
    code, position = BROKEN[sample]
    assert not result["ok"]
    assert result["error"]["code"] == code
    assert [n["broken"] for n in result["chain"]].index(True) == position
    assert f"error {code} at" in result["openssl_output"]
    assert result["meaning"] and result["repair"]["openssl"] and result["repair"]["microsoft"]


@pytest.mark.parametrize("sample", BROKEN)
def test_after_the_repair_the_same_check_passes(sets_dir, sample):
    result = check_sample(sets_dir, sample, repaired=True)
    assert result["ok"], result["openssl_output"]
    assert "server.pem: OK" in result["openssl_output"]
    assert not any(n["broken"] for n in result["chain"])
    assert [n["role"] for n in result["chain"]] == ["Server", "Middle", "Root"]


def test_the_command_shown_is_the_command_run(sets_dir):
    result = check_sample(sets_dir, "wrong-name", repaired=False)
    run = subprocess.run(shlex.split(result["command"]), capture_output=True, text=True,
                         check=False, cwd=sets_dir / "wrong-name" / "broken")
    assert run.returncode != 0 and "error 62 at" in run.stderr + run.stdout


def test_a_missing_middle_is_named_from_the_server_certificate(sets_dir):
    gap = check_sample(sets_dir, "missing-middle", repaired=False)["chain"][1]
    assert gap["missing"] and gap["name"] == "Example Issuing CA"


def test_a_pasted_private_root_is_not_trusted_until_the_visitor_says_so(sets_dir):
    pem = read(sets_dir, "expired", "fixed", "server.pem", "intermediate.pem", "root.pem")
    host = "app01.corp.example"
    first = check_pasted(pem, host, trust_root=False)
    assert first["error"]["code"] == 19 and first["can_trust_root"]
    assert [n["broken"] for n in first["chain"]] == [False, False, True]
    again = check_pasted(pem, host, trust_root=True)
    assert again["ok"], again["openssl_output"]


def test_pasted_order_does_not_matter_and_withdrawal_is_said_to_be_unchecked(sets_dir):
    pem = read(sets_dir, "withdrawn", "broken", "root.pem", "intermediate.pem", "server.pem")
    result = check_pasted(pem, "", trust_root=True)
    assert result["ok"] and result["chain"][0]["role"] == "Server"
    assert any("Withdrawal was not checked" in n for n in result["notes"])
    assert any("name was not checked" in n for n in result["notes"])


def test_a_pasted_crl_is_checked(sets_dir):
    pem = read(sets_dir, "withdrawn", "broken",
               "server.pem", "intermediate.pem", "root.pem", "crl.pem")
    assert check_pasted(pem, "", trust_root=True)["error"]["code"] == 23


@pytest.mark.parametrize("key", ["PRIVATE KEY", "RSA PRIVATE KEY", "encrypted private key"])
def test_a_private_key_is_refused(key):
    with pytest.raises(Refused, match="private key"):
        check_pasted(f"-----BEGIN {key}-----\nAAAA\n-----END {key}-----", "", False)


@pytest.mark.parametrize("text", ["hello", "-----BEGIN CERTIFICATE-----\nAAAA\n-----END CERTIFICATE-----"])
def test_text_that_is_no_certificate_is_refused(text):
    with pytest.raises(Refused):
        check_pasted(text, "", False)


@pytest.mark.parametrize("host", ["a b", "-CAfile", "x;rm -rf /", "$(id)", "a" * 300])
def test_a_server_name_that_is_not_a_name_is_refused(sets_dir, host):
    pem = read(sets_dir, "expired", "fixed", "server.pem")
    with pytest.raises(Refused):
        check_pasted(pem, host, False)


def test_text_from_a_pasted_certificate_never_reaches_a_command(tmp_path):
    subprocess.run(
        ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2",
         "-keyout", "k.pem", "-out", "c.pem", "-subj", "/CN=$(touch pwned)",
         "-addext", "subjectAltName=DNS:`id`;x", "-addext", "basicConstraints=CA:FALSE"],
        cwd=tmp_path, check=True, capture_output=True)
    result = check_pasted((tmp_path / "c.pem").read_text(), "", False)
    assert result["error"]["code"] == 18
    commands = result["command"] + result["repair"]["openssl"] + result["repair"]["microsoft"]
    assert "touch" not in commands and "`" not in commands


@pytest.mark.parametrize("sample", ["expired", "wrong-name", "not-for-servers", "withdrawn"])
def test_the_openssl_repair_command_really_makes_a_request(sets_dir, sample, tmp_path):
    command = check_sample(sets_dir, sample, repaired=False)["repair"]["openssl"]
    first = command.replace("\\\n", " ").split("\n")
    line = next(part for part in first if part.startswith("openssl req"))
    subprocess.run(shlex.split(line), cwd=tmp_path, check=True, capture_output=True)
    assert list(tmp_path.glob("*.csr"))
