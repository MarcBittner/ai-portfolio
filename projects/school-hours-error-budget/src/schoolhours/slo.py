"""Error budget counted in school hours, with multiwindow burn-rate alerts (Google SRE Workbook, ch. 5)."""

SLO = 0.999
SCHOOL_START, SCHOOL_END = 8, 16
SCHOOL_DAYS_PER_MONTH = 21
DAY = 24 * 60
WEEK = 7 * DAY
MONTH_BUDGET_PLAIN = (1 - SLO) * 30 * DAY
MONTH_BUDGET_SCHOOL = (1 - SLO) * SCHOOL_DAYS_PER_MONTH * (SCHOOL_END - SCHOOL_START) * 60

# Fixed offsets from UTC in minutes: no daylight saving.
REGIONS = {
    "sydney": ("Sydney", 600),
    "colombo": ("Colombo", 330),
    "london": ("London", 0),
    "newyork": ("New York", -300),
    "losangeles": ("Los Angeles", -480),
}
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
# (long window min, short window min, burn rate)
PAGE_RULES = [(60, 5, 14.4), (360, 30, 6.0)]


def in_school(utc_minute: int, offset: int) -> bool:
    local = (utc_minute + offset) % WEEK
    return local // DAY < 5 and SCHOOL_START * 60 <= local % DAY < SCHOOL_END * 60


def page_minute(start: int, duration: int, share: float, offset: int, gated: bool) -> int | None:
    """Minutes from the start until a paging rule is true, or None if none ever is."""
    for t in range(1, duration + 360):
        if gated and not in_school(start + t - 1, offset):
            continue
        for long, short, burn in PAGE_RULES:
            limit = burn * (1 - SLO)
            if all(share * max(0, min(t, duration) - max(0, t - w)) / w > limit + 1e-12 for w in (long, short)):
                return t
    return None


def replay(day: str, start_utc: str, duration: int, failed_percent: float, fail_open: bool, regions: list[str]) -> dict:
    hh, mm = map(int, start_utc.split(":"))
    start = DAYS.index(day) * DAY + hh * 60 + mm
    share = failed_percent / 100
    plain = duration * share / MONTH_BUDGET_PLAIN
    rows = []
    for key in REGIONS:
        if key not in regions:
            continue
        name, offset = REGIONS[key]
        school_minutes = sum(in_school(start + t, offset) for t in range(duration))
        used = school_minutes * share / MONTH_BUDGET_SCHOOL
        paged = page_minute(start, duration, share, offset, gated=not fail_open)
        if paged is not None:
            action = "page"
        elif used > 0 or fail_open:
            action = "ticket"
        else:
            action = "note"
        local = (start + offset) % WEEK
        rows.append({
            "region": key, "name": name, "local_start": f"{DAYS[local // DAY]} {local % DAY // 60:02d}:{local % 60:02d}",
            "school_minutes": school_minutes, "budget_used": round(used * 100, 1), "action": action, "page_after": paged,
        })
    worst = max(rows, key=lambda r: (r["action"] == "page", r["budget_used"]))
    return {"plain_budget_used": round(plain * 100, 1), "regions": rows, "update": update_text(worst, rows, day, start_utc, duration, failed_percent, fail_open),
            "first_check": first_check(fail_open)}


def first_check(fail_open: bool) -> str:
    if fail_open:
        return "Pages are getting through unchecked. Confirm with one test address that must be blocked, then roll back the last change or switch the filter to block on error."
    return "Lessons are losing pages. Compare the error rate by region with the last deploy and roll back before looking for the cause."


def update_text(worst, rows, day, start_utc, duration, failed_percent, fail_open) -> str:
    in_class = [r["name"] for r in rows if r["school_minutes"]]
    who = f"Classes in session: {', '.join(in_class)}." if in_class else "No affected region was in class."
    what = "some pages that should be blocked were allowed" if fail_open else "some web requests failed"
    return (f"Incident {day} {start_utc} UTC, {duration} min: {what} ({failed_percent:g}% of requests). {who} "
            f"Most affected: {worst['name']}, {worst['budget_used']:g}% of its month's school-hours budget.")


def terraform(regions: list[str]) -> str:
    out = ['variable "notification_channels" {\n  type = list(string)\n}']
    for key in REGIONS:
        if key not in regions:
            continue
        name, offset = REGIONS[key]
        local = f"vector(time() {'+' if offset >= 0 else '-'} {abs(offset) * 60})"
        gate = (f"and on() (hour({local}) >= {SCHOOL_START} < {SCHOOL_END})\n"
                f"and on() (day_of_week({local}) >= 1 <= 5)")
        for long, short, burn in PAGE_RULES:
            limit = round(burn * (1 - SLO), 6)
            windows = [f"{w // 60}h" if w % 60 == 0 else f"{w}m" for w in (long, short)]
            ratios = [f'(sum(rate(filter_requests_total{{region="{key}",result="error"}}[{w}]))\n'
                      f'  / sum(rate(filter_requests_total{{region="{key}"}}[{w}])) > {limit})' for w in windows]
            query = f"{ratios[0]}\nand {ratios[1]}\n{gate}"
            out.append(
                f'resource "google_monitoring_alert_policy" "{key}_burn_{windows[0]}" {{\n'
                f'  display_name          = "{name}: school-hours budget burning {burn:g}x ({windows[0]} and {windows[1]})"\n'
                f'  combiner              = "OR"\n'
                f'  notification_channels = var.notification_channels\n'
                f'  conditions {{\n'
                f'    display_name = "burn rate over {burn:g}"\n'
                f'    condition_prometheus_query_language {{\n'
                f'      query               = <<-EOT\n' + "".join(f"        {line}\n" for line in query.split("\n")) +
                '      EOT\n'
                '      duration            = "0s"\n'
                '      evaluation_interval = "60s"\n'
                '    }\n  }\n}')
    return "\n\n".join(out) + "\n"
