import subprocess

from build import build


def test_the_filter_the_judge_and_the_statistics_match_the_hand_worked_cases(tmp_path):
    build("tests", str(tmp_path / "tests"))
    done = subprocess.run([tmp_path / "tests"], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stdout
    assert done.stdout.count("ok ") >= 18
