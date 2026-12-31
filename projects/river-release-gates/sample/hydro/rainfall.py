# Made-up 6 hour rainfall depths (inches) by return period in years.
RETURN_PERIODS = {2: 2.1, 10: 3.4, 50: 4.9, 100: 5.7}


def six_hour_total(hourly_inches: list[float]) -> float:
    return round(sum(hourly_inches[-6:]), 2)


def return_period(depth_inches: float) -> int:
    years = 0
    for period, depth in RETURN_PERIODS.items():
        if depth_inches >= depth:
            years = period
    return years
