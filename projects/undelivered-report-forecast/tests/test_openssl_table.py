"""Every delivery's answer is the one OpenSSL gave when the sample was built."""

import shutil
import subprocess

import pytest

from reportforecast import engine


@pytest.fixture(scope="module")
def estate():
    return engine.load()


@pytest.mark.parametrize("choice", engine.CHOICES)
def test_agrees_with_openssl_for_every_delivery(estate, choice):
    result = engine.compare(estate, choice)
    assert result["missing"] == 0 and result["disagree"] == []
    assert result["agree"] == len([d for d in engine.work_out(estate, choice) if d.state != "skipped"])


@pytest.mark.skipif(not shutil.which("openssl"), reason="needs the openssl program")
def test_the_listed_dates_are_the_certificates_dates(estate):
    for certificate in estate.certificates.values():
        shown = subprocess.run(
            ["openssl", "x509", "-noout", "-enddate", "-dateopt", "iso_8601"],
            input=certificate["Certificate"], capture_output=True, text=True, check=True, timeout=30,
        ).stdout.strip()
        assert shown.split("=")[1].replace(" ", "T") == certificate["NotAfterDate"]
