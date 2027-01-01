"""Which zone a postcode is in, by its first two digits."""

ZONE_OF = {"10": 1, "20": 2, "30": 3, "40": 2, "90": 4}


def zone_of(postcode):
    zone = ZONE_OF.get(str(postcode)[:2])
    if zone is None:
        raise ValueError(f"no zone for postcode {postcode}")
    return zone
