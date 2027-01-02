"""python -m alarmcheck alarm.json: ends with 1 when the alarm misses more bad releases than agreed."""

import json
import sys

from .alarm import Alarm, score
from .checks import BadAlarm, parse


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    try:
        if len(argv) != 1:
            raise BadAlarm("Give one file: python -m alarmcheck alarm.json")
        with open(argv[0]) as f:
            data = json.load(f)
        alarm: Alarm = parse(data)
        agreed = data.get("may_miss")
        if type(agreed) is not int or agreed < 0:
            raise BadAlarm("may_miss must be a whole number, 0 or more.")
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 2
    got = score(alarm)
    missed = got["bad"] - got["bad_stopped"]
    print(f"Stops {got['bad_stopped']} of {got['bad']} bad releases and {got['good_stopped']} of {got['good']} good ones. Misses {missed}, agreed at most {agreed}.")
    return 1 if missed > agreed else 0


if __name__ == "__main__":
    raise SystemExit(main())
