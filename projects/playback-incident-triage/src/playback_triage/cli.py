"""Print the incidents found in the seeded sample."""

from playback_triage.analysis import describe, find_incidents
from playback_triage.events import Store, generate


def main() -> None:
    s = Store()
    s.ingest(generate())
    print(s.stats())
    for inc in find_incidents(list(s.rows.values())):
        print(inc["id"], inc["remedy"]["class"], describe(inc))


if __name__ == "__main__":
    main()
