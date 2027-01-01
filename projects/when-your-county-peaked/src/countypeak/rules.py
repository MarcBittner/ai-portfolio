"""What "the most people" means, and what is counted from it."""

YEARS = list(range(1900, 2021, 10))

# Codes that changed by a new name only: the same land, so the history moves with it.
RENAMED = {"02270": "02158", "46113": "46102", "12025": "12086"}


def history(fips, old, counts2000, counts2010, counts2020):
    """Thirteen counts for a 2020 county; None where that census did not count it."""
    codes = [fips] + [was for was, now in RENAMED.items() if now == fips]

    def first(table):
        return next((table[c] for c in codes if c in table), None)

    early = first(old) or [None] * 10
    return list(early) + [first(counts2000), first(counts2010), counts2020]


def peak(counts):
    """The census of the largest count. A tie takes the later census: the last time it held that many."""
    return max((n, year) for year, n in zip(YEARS, counts) if n is not None)[1]


def peak_within_borders(counts, since):
    """The largest census among those taken after the county's borders last changed much."""
    if since is None:
        return None
    kept = [n if year >= since else None for year, n in zip(YEARS, counts)]
    return peak(kept) if any(n is not None for n in kept) else None


def facts(counties):
    """Every number the page and the README state, counted from the counties."""
    by_census = [0] * len(YEARS)
    people_by_census = [0] * len(YEARS)
    grew = dated = before_change = past_within = 0
    for c in counties:
        counts, since = c["counts"], c["since"]
        top = peak(counts)
        by_census[YEARS.index(top)] += 1
        people_by_census[YEARS.index(top)] += counts[-1]
        if counts[-2] is not None and counts[-1] > counts[-2]:
            grew += 1
        within = peak_within_borders(counts, since)
        if within is not None:
            dated += 1
            before_change += top < since
            past_within += within < 2020
    return {
        "counties": len(counties),
        "byCensus": by_census,
        "past": len(counties) - by_census[-1],
        "peakedBy1950": sum(by_census[: YEARS.index(1950) + 1]),
        "people": sum(people_by_census),
        "peopleByCensus": people_by_census,
        "peopleAtLargest": people_by_census[-1],
        "peoplePeakedBy1950": sum(people_by_census[: YEARS.index(1950) + 1]),
        "grew2010s": grew,
        "dated": dated,
        "peakBeforeBorderChange": before_change,
        "pastWithinBorders": past_within,
    }
