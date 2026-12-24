"""Does a red scan make the script red? Each case is also run in a real shell, with a scan that exits 1."""

import os
import shutil
import subprocess

import pytest

from gatedesk import shell
from gatedesk.model import Control, Run

LOOSE = shell.Mode(False, False)
ERREXIT = shell.Mode(True, False)
STRICT = shell.Mode(True, True)
MODES = {"loose": (LOOSE, []), "errexit": (ERREXIT, ["-e"]), "strict": (STRICT, ["-eo", "pipefail"])}

# script: exit status of the whole script under loose, errexit, strict, worked out by hand
CASES = {
    "scan": (1, 1, 1),
    "scan | tee out.txt": (0, 0, 1),
    "scan | tee out.txt | cat": (0, 0, 1),
    "scan\necho done": (0, 1, 1),
    "scan; echo done": (0, 1, 1),
    "scan || true": (0, 0, 0),
    "scan || echo 'found some'": (0, 0, 0),
    "scan || exit 1": (1, 1, 1),
    "scan || { echo bad; exit 3; }": (1, 1, 1),
    "scan && echo clean": (1, 1, 1),
    "scan && echo clean\necho next": (0, 0, 0),
    "set -e\nscan\necho done": (1, 1, 1),
    "set -e\nscan | tee out.txt\necho done": (0, 0, 1),
    "set -eo pipefail\nscan | tee out.txt\necho done": (1, 1, 1),
    "set -euo pipefail\nscan | tee out.txt": (1, 1, 1),
    "set -o errexit -o pipefail\nscan | tee out.txt\necho x": (1, 1, 1),
    "set +e\nscan\necho done": (0, 0, 0),
    "set +e\nscan\nrc=$?\necho $rc\nexit $rc": (1, 1, 1),
    "scan || rc=$?\necho done\nexit ${rc}": (1, 1, 1),
    "set +e\nscan\nif [ $? -ne 0 ]; then echo bad; exit 1; fi\necho ok": (1, 1, 1),
    "set +e\nscan\nif [ $? -eq 0 ]; then echo good; fi\necho ok": (0, 0, 0),
    "if ! scan; then echo bad; exit 1; fi\necho ok": (1, 1, 1),
    "if scan; then echo clean; fi\necho ok": (0, 0, 0),
    "if scan; then echo clean; else echo bad; exit 2; fi": (1, 1, 1),
    "! scan": (0, 0, 0),
    "out=$(scan)\necho \"$out\"": (0, 1, 1),
    "echo \"$(scan)\"": (0, 0, 0),
    "export OUT=$(scan)": (0, 0, 0),
    "( scan )": (1, 1, 1),
    "( scan; echo in ) && echo out": (0, 0, 0),
    "{ scan; echo in; } | cat": (0, 0, 1),
    "for i in a b; do scan; done": (1, 1, 1),
    "for i in a b; do scan; echo $i; done": (0, 1, 1),
    "bash -c 'scan; echo inner'\necho x": (0, 0, 0),
    "bash -ec 'scan; echo inner'": (1, 1, 1),
    "check() { scan; }\ncheck\necho done": (0, 1, 1),
    "check() { scan; echo in; }\ncheck || exit 1": (0, 0, 0),
    "scan \\\n  --deep \\\n  --all\necho done": (0, 1, 1),
    "cat <<EOF > notes.txt\nscan || true\nEOF\nscan": (1, 1, 1),
    "# scan || true\nscan # || true": (1, 1, 1),
    "echo 'scan || true'\nscan": (1, 1, 1),
    "scan > out.txt 2>&1": (1, 1, 1),
    "scan 2>&1 | tee out.txt && echo ok": (0, 0, 1),
    "scan &\nwait": (0, 0, 0),
    "case a in a) scan ;; *) echo no ;; esac": (1, 1, 1),
    "exec scan\necho never": (1, 1, 1),
    "scan\nexit 0": (0, 1, 1),
}


def numbered(script):
    for number, atom in enumerate(script.atoms):
        atom.id = str(number)
    return script


def drill(text, mode):
    script = numbered(shell.parse(text, 1))
    atom = next(a for a in script.atoms if "scan" in a.argv[:2] and a.argv[0] in ("scan", "exec"))
    run = Run(Control("scan", 1, "scan", True, "", atom=atom.id))
    return shell.execute(script, mode, run), run


@pytest.mark.parametrize("name", MODES)
@pytest.mark.parametrize("text", CASES)
def test_status_when_the_scan_is_red(text, name):
    assert drill(text, MODES[name][0])[0] == CASES[text][list(MODES).index(name)]


@pytest.mark.skipif(not shutil.which("bash"), reason="needs bash")
@pytest.mark.parametrize("name", MODES)
def test_the_table_is_what_real_bash_does(name, tmp_path):
    scan = tmp_path / "scan"
    scan.write_text("#!/bin/sh\nexit 1\n")
    scan.chmod(0o755)
    env = {"PATH": f"{tmp_path}:{os.environ['PATH']}"}
    for text, expected in CASES.items():
        file = tmp_path / "script.sh"
        file.write_text(text + "\n")
        done = subprocess.run(["bash", *MODES[name][1], str(file)], cwd=tmp_path, env=env, capture_output=True)
        assert min(done.returncode, 1) == expected[list(MODES).index(name)], text


@pytest.mark.parametrize("text", CASES)
def test_every_script_is_green_when_the_scan_is_green(text):
    if text.startswith("! "):
        return
    assert shell.execute(numbered(shell.parse(text, 1)), STRICT, Run(None)) == 0


def test_a_script_that_reads_the_report_afterwards_is_not_judged():
    text = "scan -o report.json || true\nif grep -q CRITICAL report.json; then exit 1; fi"
    assert drill(text, STRICT)[0] is None
    text = "scan -o report.json || true\nCOUNT=$(jq .critical report.json)\n[ \"$COUNT\" -gt 0 ] && exit 1\necho ok"
    assert drill(text, STRICT)[0] is None


def test_an_unrelated_guard_does_not_blur_the_answer():
    text = "scan || true\nif [ -z \"$TOKEN\" ]; then echo missing; exit 1; fi\necho ok"
    assert drill(text, STRICT)[0] == 0


def test_the_loss_names_the_line_and_the_command_that_hid_it():
    _, run = drill("echo start\nscan | tee out.txt\necho end", ERREXIT)
    assert (run.loss.kind, run.loss.line) == ("pipe", 2)
    assert "tee" in run.loss.text
    _, run = drill("scan\nkubectl version", LOOSE)
    assert (run.loss.kind, run.loss.line) == ("next", 1)


def test_powershell_keeps_the_last_native_exit_code():
    def red(text):
        script = numbered(shell.parse_powershell(text, 1))
        atom = next(a for a in script.atoms if a.argv[0] == "scan")
        return shell.execute(script, shell.Mode(False, False), Run(Control("scan", 1, "scan", True, "", atom=atom.id)))

    assert red("scan") == 1
    assert red("scan\nWrite-Host done") == 1
    assert red("scan\nkubectl version") == 0
    assert red("scan\nif ($LASTEXITCODE -ne 0) { exit 1 }\nkubectl version") == 1


@pytest.mark.parametrize("text", ["if scan; then", "echo 'open", "$(", "case x in", "( scan"])
def test_broken_scripts_are_reported_not_guessed(text):
    from gatedesk.errors import ReadError

    with pytest.raises(ReadError):
        shell.parse(text, 1)
