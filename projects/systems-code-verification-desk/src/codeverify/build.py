"""Compile every task's candidate and correction once, so a visitor's run only executes them."""
import shutil
import subprocess
import sys

from .tasks import BUILD, EXT, TASKS, VARIANTS, catalog

CPP = ["-std=c++17", "-O1", "-g", "-pthread"]
ASAN = ["-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-static-libasan", "-static-libubsan"]


def run(cmd, cwd):
    subprocess.run(cmd, cwd=cwd, check=True)


def build(language=None):
    for task in catalog().values():
        if language and task["language"] != language:
            continue
        src = TASKS / task["id"]
        ext = EXT[task["language"]]
        for variant in VARIANTS:
            out = BUILD / task["id"] / variant
            shutil.rmtree(out, ignore_errors=True)
            out.mkdir(parents=True)
            shutil.copy(src / f"{variant}.{ext}", out / f"solution.{ext}")
            for check in src.glob("checks*"):
                shutil.copy(check, out / check.name)
            if task["language"] == "go":
                (out / "go.mod").write_text("module solution\n\ngo 1.22\n")
                run(["go", "test", "-c", "-o", "plain.test"], out)
                run(["go", "test", "-race", "-c", "-o", "race.test"], out)
            elif task["language"] == "cpp":
                run(["g++", *CPP, "checks.cpp", "-o", "plain.bin"], out)
                for layer in task["layers"]:
                    run(["g++", *CPP, *ASAN, "checks.cpp", "-o", f"{layer['id']}.bin"], out)


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else None)
