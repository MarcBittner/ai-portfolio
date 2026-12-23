import sys
from pathlib import Path

from .gate import check
from .terraform import TerraformError


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("usage: python -m envgate path/to/main.tf", file=sys.stderr)
        return 2
    try:
        report = check(Path(argv[0]).read_text())
    except (OSError, TerraformError) as exc:
        print(exc, file=sys.stderr)
        return 2
    for f in report["findings"]:
        print(f"BLOCK [{f['control']}] {f['address']}: {f['title']} ({', '.join(f['environments'])})")
    for env in report["environments"]:
        for step in env["plan"]:
            if step["data_loss"]:
                print(f"BLOCK [data loss] {env['name']}: {step['action']} {step['address']}")
    print("passed" if report["passed"] else "failed")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
