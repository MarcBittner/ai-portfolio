"""The five models of the report as SQL. Each one can be built for one day, for some visitors, or in full."""

import datetime as dt

from .data import FIRST

ORDER = ["sessions", "signup_credit", "ad_revenue", "article_day", "article_week"]
KEYS = {
    "sessions": ["visitor_id", "start_time"],
    "signup_credit": ["signup_id"],
    "ad_revenue": ["day", "article_id", "network"],
    "article_day": ["day", "article_id"],
    "article_week": ["day", "article_id"],
}


def week_of(day: str) -> str:
    d = dt.date.fromisoformat(day)
    return str(d - dt.timedelta(days=(d - FIRST).days % 7))


def sessions(views: str, visitors: str = "", day: str = "") -> str:
    """A session ends after 30 minutes without a view. It belongs to the day it starts on."""
    if day:
        visitors = f"select visitor_id from {views} where cast(event_time as date) = date '{day}'"
    return f"""
    with marked as (
      select *, event_time - lag(event_time) over w as gap from {views}
      {f"where visitor_id in ({visitors})" if visitors else ""}
      window w as (partition by visitor_id order by event_time, event_id)
    ), numbered as (
      select *, count(*) filter (gap is null or gap > interval 30 minute)
        over (partition by visitor_id order by event_time, event_id) as n from marked
    )
    select * from (
      select visitor_id, min(event_time) as start_time, max(event_time) as end_time,
        cast(min(event_time) as date) as day, first(article_id order by event_time, event_id) as entry_article,
        count(*) as views
      from numbered group by visitor_id, n
    ) {f"where day = date '{day}'" if day else ""}"""


def signup_credit(views: str, signups: str, visitors: str = "", day: str = "") -> str:
    """A signup is credited to the last article its visitor read in the 7 days before."""
    where = f"where cast(s.signup_time as date) = date '{day}'" if day else ""
    where = where or (f"where s.visitor_id in ({visitors})" if visitors else "")
    return f"""
    select s.signup_id, s.visitor_id, cast(s.signup_time as date) as day,
      last(v.article_id order by v.event_time, v.event_id) as article_id
    from {signups} s left join {views} v on v.visitor_id = s.visitor_id
      and v.event_time <= s.signup_time and v.event_time >= s.signup_time - interval 7 day
    {where} group by all"""


def ad_revenue(views: str, revenue: str, day: str = "") -> str:
    """Networks report one amount a day. It is split over the articles by their views; '-' takes what has no views."""
    on = f"and r.day = date '{day}'" if day else ""
    return f"""
    with read as (
      select cast(event_time as date) as day, article_id, count(*) as views from {views}
      {f"where cast(event_time as date) = date '{day}'" if day else ""} group by all
    ), total as (select day, sum(views) as views from read group by day)
    select r.day, coalesce(a.article_id, '-') as article_id, r.network,
      cast(case when a.article_id is null then r.revenue else cast(r.revenue as double) * a.views / t.views end
        as decimal(18, 6)) as revenue
    from {revenue} r left join read a on a.day = r.day left join total t on t.day = r.day where true {on}"""


def article_day(views: str, built: str, day: str = "") -> str:
    def on(column: str) -> str:
        return f"where {column} = date '{day}'" if day else ""

    zero = "cast(0 as decimal(18, 6))"
    return f"""
    select day, article_id, cast(sum(views) as bigint) as views, cast(sum(sessions) as bigint) as sessions,
      cast(sum(ad_revenue) as decimal(18, 6)) as ad_revenue, cast(sum(signups) as bigint) as signups
    from (
      select cast(event_time as date) as day, article_id, 1 as views, 0 as sessions, {zero} as ad_revenue, 0 as signups
      from {views} {on("cast(event_time as date)")}
      union all select day, entry_article, 0, 1, {zero}, 0 from {built}.sessions {on("day")}
      union all select day, article_id, 0, 0, revenue, 0 from {built}.ad_revenue {on("day")}
      union all select day, coalesce(article_id, '-'), 0, 0, {zero}, 1 from {built}.signup_credit {on("day")}
    ) group by day, article_id"""


def article_week(built: str, day: str = "") -> str:
    where = f"where day >= date '{day}' and day < date '{day}' + 7" if day else ""
    start = f"date '{FIRST}' + cast(floor((day - date '{FIRST}') / 7) as integer) * 7"
    return f"""
    select cast({start} as date) as day, article_id, cast(sum(views) as bigint) as views,
      cast(sum(sessions) as bigint) as sessions, cast(sum(ad_revenue) as decimal(18, 6)) as ad_revenue,
      cast(sum(signups) as bigint) as signups
    from {built}.article_day {where} group by 1, 2"""


def build(model: str, db: str, built: str, suffix: str = "", day: str = "") -> str:
    """The SELECT of one model. built is the schema it reads other models from; suffix picks the raw tables."""
    views, revenue = f"{db}.raw.page_views{suffix}", f"{db}.raw.ad_revenue{suffix}"
    built = f"{db}.{built}"
    return {
        "sessions": lambda: sessions(views, day=day),
        "signup_credit": lambda: signup_credit(views, f"{db}.raw.signups", day=day),
        "ad_revenue": lambda: ad_revenue(views, revenue, day=day),
        "article_day": lambda: article_day(views, built, day=day),
        "article_week": lambda: article_week(built, day=day),
    }[model]()
