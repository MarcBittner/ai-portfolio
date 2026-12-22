"""Pipeline step: python -m desk.gate https://host conversion-api. Exit 0 ship, 1 hold."""

import json
import sys
import urllib.error
import urllib.request


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    url = f"{argv[0].rstrip('/')}/api/gate/{argv[1]}"
    try:
        with urllib.request.urlopen(url, timeout=15) as r:
            body = json.load(r)
    except urllib.error.HTTPError as e:
        if e.code != 409:
            print(f"gate unavailable: HTTP {e.code}", file=sys.stderr)
            return 2
        body = json.load(e)
    except OSError as e:
        print(f"gate unavailable: {e}", file=sys.stderr)
        return 2
    print(f"{body['gate']}: {body['reason']}")
    return 1 if body["gate"] == "HOLD" else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
