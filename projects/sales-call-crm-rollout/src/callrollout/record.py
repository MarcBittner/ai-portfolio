"""Reads the labelled calls with a model behind LLM_GATEWAY_URL and prints a run to paste into the page.

python -m callrollout.record --model NAME > run.csv
"""
import argparse
import csv
import os
import sys

from . import bench, gateway, rules


def main() -> int:
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--model", required=True, help="the model name to send")
    os.environ["LLM_MODEL_RECORD"] = a.parse_args().model
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(["call", "field", "value", "quote"])
    failed = 0
    for c in bench.calls().values():
        try:
            got, _ = gateway.ask("record", list(rules.FIELDS), c["text"], c["date"], limit=False)
        except gateway.GatewayError as e:
            print(f"{c['id']}: {e}", file=sys.stderr)
            failed += 1
            continue
        out.writerows([c["id"], f, *got.get(f, ("", ""))] for f in rules.FIELDS)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
