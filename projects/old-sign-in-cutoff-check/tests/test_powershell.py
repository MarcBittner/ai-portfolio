"""Every script through PowerShell's own parser, and the pure part of collect.ps1."""

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from cutoff import engine
from cutoff.powershell import item_lines, scripts

COLLECT = Path(__file__).parents[1] / "scripts" / "collect.ps1"
PWSH = os.environ.get("PWSH") or shutil.which("pwsh")
needs_pwsh = pytest.mark.skipif(not PWSH, reason="PowerShell is not installed")


def written():
    for choice in (1, 2, 3):
        for client in engine.check(choice)["clients"].values():
            for kind, text in scripts(client, choice).items():
                yield f"{client['key']}-{choice}-{kind}.ps1", text
            for number, item in enumerate(client["stops"] + client["unknown"]):
                yield f"{client['key']}-{choice}-row{number}.ps1", "\n".join(item_lines(item))


def test_only_accounts_named_in_the_table_are_written_to():
    run = engine.check(3)
    for client in run["clients"].values():
        change = scripts(client, 3).get("change", "")
        allowed = {a["account"] for a in client["accounts"] if a["renewed"] or a["trial"]}
        assert set(re.findall(r"sAMAccountName=([^)$]+\$?)\)", change)) - {"$_"} <= allowed
        if change:
            assert "$WhatIfPreference = $true" in change
    stopping = {a["account"] for c in engine.check(1)["clients"].values() for a in c["stops"]}
    renewed = {a["account"] for c in run["clients"].values() for a in c["accounts"]
               if a["renewed"]}
    assert renewed and renewed <= stopping
    assert not scripts(run["clients"]["summit"], 1)
    assert "svc-web" not in scripts(run["clients"]["oakline"], 3)["change"]
    assert "=36}" in scripts(run["clients"]["riverside"], 3)["change"]


@needs_pwsh
def test_every_script_parses(tmp_path):
    for name, text in written():
        (tmp_path / name).write_text(text)
    shutil.copy(COLLECT, tmp_path)
    check = (
        "$bad = 0; Get-ChildItem -Filter *.ps1 | ForEach-Object { $errors = $null;"
        "[System.Management.Automation.Language.Parser]::ParseFile($_.FullName, [ref]$null,"
        "[ref]$errors) | Out-Null; if ($errors) { $bad++; Write-Output \"$($_.Name): $errors\" } };"
        "Write-Output \"bad=$bad count=$((Get-ChildItem -Filter *.ps1).Count)\""
    )
    out = subprocess.run([PWSH, "-NoProfile", "-Command", check], cwd=tmp_path, check=True,
                         capture_output=True, text=True, timeout=120).stdout
    assert "bad=0 " in out, out


@needs_pwsh
def test_collect_turns_a_directory_object_into_a_row():
    code = (
        f". '{COLLECT}'; "
        "$o = [pscustomobject]@{ sAMAccountName='svc-a'; ObjectClass='user'; operatingSystem='';"
        "'msDS-SupportedEncryptionTypes'=$null; pwdLastSet=127867000000000000;"
        "servicePrincipalName=@('HTTP/a','HTTP/b') }; "
        "ConvertTo-AccountRow $o | ConvertTo-Csv; \"[$(ConvertTo-DayText 0)]\""
    )
    out = subprocess.run([PWSH, "-NoProfile", "-Command", code], check=True, capture_output=True,
                         text=True, timeout=120).stdout
    assert '"svc-a","user","",,"2006-03-' in out
    assert '"HTTP/a"' in out and "[]" in out
