"""Real football tables from data/raw (argv[1] or $DATA_HOME = data folder's parent). Needs duckdb, pandas, scikit-learn."""
import datetime as dt
import glob
import json
import os
import re
import sys
import unicodedata
import warnings

import duckdb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore", category=FutureWarning)
F = sys.argv[1] if len(sys.argv) > 1 else os.environ["DATA_HOME"]
RAW, OUT = f"{F}/data/raw", f"{F}/data/out/football"
NOW, TODAY = 2026, "2026-12-28"
POS_NEED = ["QB", "RB", "WR", "TE", "OL", "DL", "LB", "CB", "S"]
POS_WORD = {"QB": "quarterback", "RB": "running back", "WR": "wide receiver", "TE": "tight end", "OL": "offensive lineman",
            "DL": "defensive lineman", "LB": "linebacker", "CB": "cornerback", "S": "safety"}
WINDOW = "January 4 to February 8, 2027"
db = duckdb.connect()


def q(sql):
    return db.execute(sql).df()


def read(pattern):
    d = q(f"select * from read_parquet('{RAW}/{pattern}', union_by_name=true)")
    for c in d.columns:
        if d[c].dtype == object or str(d[c].dtype) in ("str", "string"):
            d[c] = d[c].astype(object).where(d[c].notna() & ~d[c].isin(["None", "nan", "NaN", ""]), None)
    return d


def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9 ]", "", s.replace("-", " "))
    return " ".join(w for w in s.split() if w not in ("jr", "sr", "ii", "iii", "iv", "v"))


def num(s):
    return pd.to_numeric(s, errors="coerce")


def ids(s):
    return num(s).astype("Int64").astype(str)


updated = {}
_idx = json.load(open(f"{F}/data/raw_index.json"))
for x in (_idx if isinstance(_idx, list) else _idx.get("files", [])):
    updated[f"{x.get('tag')}__{x.get('file')}"] = str(x.get("updated"))[:10]


USUAL = {"height": dict(QB=74, RB=70, WR=72, TE=76, OL=77, DL=75, LB=73, CB=71, S=72, K=72, P=73, LS=73),
         "weight": dict(QB=210, RB=205, WR=190, TE=240, OL=305, DL=275, LB=228, CB=185, S=198, K=190, P=200, LS=225)}


def asof(prefix, season=NOW):
    return updated.get(f"{prefix}_{season}.parquet", TODAY)


GROUP = {"QB": "QB", "RB": "RB", "FB": "RB", "WR": "WR", "TE": "TE", "OL": "OL", "OT": "OL", "G": "OL", "OG": "OL", "C": "OL",
         "IOL": "OL", "OC": "OL", "DL": "DL", "DE": "DL", "DT": "DL", "NT": "DL", "EDGE": "DL", "SDE": "DL", "WDE": "DL", "LB": "LB",
         "ILB": "LB", "OLB": "LB", "CB": "CB", "S": "S", "FS": "S", "SS": "S", "DB": "CB", "PK": "K", "K": "K", "P": "P", "LS": "LS",
         "PRO": "QB", "DUAL": "QB", "APB": "RB", "ATH": "ATH"}

# teams by season
tm = read("espn_cfb_teams__*.parquet")
tm["team_id"], tm["season"] = ids(tm.team_id), num(tm.season).astype(int)
P4 = {"SEC", "Big Ten", "Big 12", "ACC"}


def level_of(tid, conf, cls, season):
    if cls == "fcs":
        return "FCS"
    if tid == "87" or conf in P4 or (conf == "Pac-12" and season <= 2023):
        return "Power Four"
    return "Group of Six"


# rosters
ro = read("espn_cfb_rosters__cfb_rosters_20*.parquet")
ro = ro[ro.division.isin(["fbs", "fcs"])].copy()
ro["season"] = num(ro.season).astype(int)
ro["pid"], ro["team_id"] = ids(ro.athlete_id), ids(ro.team_id)
ro["name"] = ro.full_name.fillna(ro.display_name)
ro = ro[ro["name"].notna() & (ro.pid != "<NA>") & ~ro.pid.str.startswith("-")]
for c in ("name", "first_name", "last_name"):
    ro[c] = ro[c].str.replace(r"\s*\bESPN\b", "", regex=True).str.strip()
ro["key"] = ro["name"].map(norm)

tinfo = {(r.team_id, r.season): r for r in tm.itertuples()}
rdiv = ro.drop_duplicates(["team_id", "season"]).set_index(["team_id", "season"]).division.to_dict()


def tlevel(tid, season):
    r = tinfo.get((tid, season))
    cls = rdiv.get((tid, season)) or (r.classification if r else None)
    if cls not in ("fbs", "fcs"):
        return None
    conf = (r.cfbd_conference or r.conference_short_name) if r else None
    return level_of(tid, conf, cls, season)


def tname(tid, season):
    r = tinfo.get((tid, season)) or tinfo.get((tid, NOW))
    return (r.school or r.location) if r else None


# box scores: defence and kicking, only team-seasons the box really covers
box = read("espn_cfb_player_box__*.parquet")
box["season"] = num(box.season).astype(int)
box["pid"], box["team_id"] = ids(box.athlete_id), ids(box.team_id)
games = box.groupby(["team_id", "season"]).game_id.nunique()
covered = set(games[games >= 8].index)
box = box[[k in covered for k in zip(box.team_id, box.season)]].copy()
for c, n in [("totalTackles", "tackles"), ("sacks", "sacks"), ("tacklesForLoss", "tfl"), ("passesDefended", "pd")]:
    box[n] = num(box[c]).where(box.category == "defensive")
box["ints"] = num(box.interceptions).where(box.category == "interceptions")
fg = box["fieldGoalsMade/fieldGoalAttempts"].str.split("/", expand=True)
xp = box["extraPointsMade/extraPointAttempts"].str.split("/", expand=True)
box["fgm"], box["fga"], box["xpm"] = num(fg[0]), num(fg[1]), num(xp[0])
bx = box.groupby(["pid", "season"])[["tackles", "sacks", "tfl", "pd", "ints", "fgm", "fga", "xpm"]].sum(min_count=1)
bg = box.groupby(["pid", "season"]).game_id.nunique()


def season_table(kind, cols):
    d = read(f"espn_cfb_{kind}__*.parquet")
    d["season"], d["pid"] = num(d.season).astype(int), ids(d.player_id)
    for c in cols:
        d[c] = num(d[c])
    return d.groupby(["pid", "season"])[cols].sum(min_count=1).to_dict("index")


pas = season_table("passing", ["yards", "passing_td", "pass_int", "comp", "att"])
rus = season_table("rushing", ["yards", "rushing_td", "plays"])
rec = season_table("receiving", ["yards", "passing_td", "comp", "targets"])
bxd = bx.to_dict("index")


def stat_list(pid, season, pos, gp, gs):
    out = []

    def add(k, label, v):
        if v is not None and not pd.isna(v):
            out.append({"k": k, "label": label, "v": int(v) if float(v) == int(v) else round(float(v), 1)})

    p, r, c, b = (d.get((pid, season), {}) for d in (pas, rus, rec, bxd))
    if pos == "QB":
        add("pass_yds", "Passing yards", p.get("yards")); add("pass_td", "Passing touchdowns", p.get("passing_td"))
        add("pass_int", "Interceptions thrown", p.get("pass_int"))
        if p.get("att"):
            add("comp_pct", "Completion %", 100 * p["comp"] / p["att"])
        add("rush_yds", "Rushing yards", r.get("yards"))
    elif pos == "RB":
        add("rush_yds", "Rushing yards", r.get("yards")); add("carries", "Carries", r.get("plays"))
        add("rush_td", "Rushing touchdowns", r.get("rushing_td")); add("rec_yds", "Receiving yards", c.get("yards"))
    elif pos in ("WR", "TE"):
        add("rec_yds", "Receiving yards", c.get("yards")); add("rec", "Catches", c.get("comp"))
        add("rec_td", "Receiving touchdowns", c.get("passing_td")); add("targets", "Targets", c.get("targets"))
    elif pos in ("DL", "LB", "CB", "S"):
        add("tackles", "Tackles", b.get("tackles")); add("sacks", "Sacks", b.get("sacks")); add("ints", "Interceptions", b.get("ints"))
        add("tfl", "Tackles for loss", b.get("tfl")); add("pd", "Passes defended", b.get("pd"))
    elif pos == "K":
        add("fg_made", "Field goals", b.get("fgm")); add("fg_att", "Field goal tries", b.get("fga")); add("xp_made", "Extra points", b.get("xpm"))
    elif pos == "OL":
        add("gs", "Games started", gs)
    add("gp", "Games played", gp)
    return out[:6]


MAIN = {"QB": ("pass_yds", "Passing yards"), "RB": ("rush_yds", "Rushing yards"), "WR": ("rec_yds", "Receiving yards"),
        "TE": ("rec_yds", "Receiving yards"), "DL": ("tackles", "Tackles"), "LB": ("tackles", "Tackles"), "CB": ("tackles", "Tackles"),
        "S": ("tackles", "Tackles"), "K": ("fg_made", "Field goals"), "OL": ("gs", "Games started")}

# NCAA rosters: map their teams by shared player names, then players by team + name (+ jersey)
nc = read("ncaa_mfb_rosters__*.parquet")
nc["season"] = num(nc.season).astype(int)
nc = nc[nc.player_name.notna()].copy()
nc["key"] = nc.player_name.map(norm)
pairs = nc[["season", "team_name", "key"]].drop_duplicates().merge(ro[["season", "team_id", "key"]].drop_duplicates(), on=["season", "key"])
pairs = pairs.groupby(["season", "team_name", "team_id"]).size().rename("n").reset_index().sort_values("n", ascending=False)
best = pairs.drop_duplicates(["season", "team_name"])
best = best[best.n >= 20].drop_duplicates(["season", "team_id"])
nc = nc.merge(best[["season", "team_name", "team_id"]], on=["season", "team_name"], how="inner", suffixes=("_ncaa", ""))
for c in ("games_played", "games_started"):
    nc[c] = num(nc[c])
tot = nc.groupby(["season", "team_id"])[["games_played", "games_started"]].transform("max")
nc["gp"] = nc.games_played.where(tot.games_played > 0)
nc["gs"] = nc.games_started.where(tot.games_started > 0)
# 2026 NCAA rosters were cut after 2 or 3 games: not season totals
nc.loc[nc.season == NOW, ["gp", "gs"]] = np.nan
hw = nc.height.str.extract(r"^(\d)-(\d{1,2})$")
nc["ht"] = num(hw[0]) * 12 + num(hw[1])
nc["wt"] = num(nc.weight)
nc["jn"] = num(nc.jersey)
nc["position_ncaa"] = nc.position
a = ro[["season", "team_id", "pid", "key", "jersey"]].copy()
a["jn"] = num(a.jersey)
m = a.merge(nc[["season", "team_id", "key", "jn", "player_class", "position_ncaa", "ht", "wt", "hometown", "high_school", "gp", "gs"]],
            on=["season", "team_id", "key"], suffixes=("", "_n"))
m["j"] = (m.jn == m.jn_n).astype(int)
m = m.sort_values("j", ascending=False)
amb = m.groupby(["season", "team_id", "pid"]).agg(n=("j", "size"), j=("j", "sum"))
bad = set(amb[(amb.n > 1) & (amb.j != 1)].index)
m = m.drop_duplicates(["season", "team_id", "pid"])
m = m[[k not in bad for k in zip(m.season, m.team_id, m.pid)]]

ro = ro.merge(m.drop(columns=["key", "jersey", "jn", "jn_n", "j"]), on=["season", "team_id", "pid"], how="left", suffixes=("", "_n"))
CLS = {"Fr.": "FR", "So.": "SO", "Jr.": "JR", "Sr.": "SR", "Gr.": "GR"}
ro["cls"] = ro.player_class.map(CLS).fillna(ro.experience_abbreviation.where(ro.experience_abbreviation.isin(["FR", "SO", "JR", "SR", "GR"])))


def pos_of(e, n):
    e = None if e in ("-", "PR") else e
    if e in ("DB", None) and isinstance(n, str) and n in GROUP and (e is None or GROUP[n] in ("S", "CB")):
        return GROUP[n]
    return GROUP.get(e)


ro["pos"] = [pos_of(e, n) for e, n in zip(ro.position_abbreviation, ro.position_ncaa)]

# one team per player and season
seen = set(zip(box.pid, box.season, box.team_id))
ro["inbox"] = [k in seen for k in zip(ro.pid, ro.season, ro.team_id)]
ro["inn"] = ro.player_class.notna()
ro = ro.sort_values(["pid", "season", "inbox", "inn", "team_id"], ascending=[True, True, False, False, True]).drop_duplicates(["pid", "season"])
ro = ro.reset_index(drop=True)
for c in ("gp", "gs"):
    ro[c] = num(ro[c])
# Box scores count a game only when a player has a statistic in it. That says nothing about a lineman, so his stay empty.
ro["gp"] = ro.gp.fillna(pd.Series([np.nan if g in ("OL", "LS", None) else bg.get((p, s), np.nan) for p, s, g in zip(ro.pid, ro.season, ro.pos)], index=ro.index))

hist = {}
for r in ro[["pid", "season", "team_id", "cls", "division"]].itertuples(index=False):
    hist.setdefault(r.pid, []).append(r)

# coaches
coach = {}
for y in range(2020, 2027):
    for c in json.load(open(f"{RAW}/cfbd_coaches_{y}.json")):
        for s in c["seasons"]:
            if s["year"] == y:
                coach.setdefault((str(s["teamId"]), y), []).append(
                    (f"{c['firstName']} {c['lastName']}", (c.get("hireDate") or "")[:10], s["games"]))


def cur_coach(tid, y):
    e = coach.get((tid, y))
    return max(e, key=lambda x: x[1]) if e else None


def changed(tid, y):
    e, prev = coach.get((tid, y)), cur_coach(tid, y - 1)
    if not e or not prev:
        return None
    return any(x[1] >= f"{y}-08-01" for x in e) or cur_coach(tid, y)[0] != prev[0]


def day(s):
    return dt.date.fromisoformat(s).strftime("%B %-d, %Y")


# teams
cfbd_teams = json.load(open(f"{RAW}/cfbd_teams.json"))
now_ids = set(ro[ro.season == NOW].team_id) | set(tm[(tm.season == NOW) & tm.classification.isin(["fbs", "fcs"])].team_id)
cft = {str(t["id"]): t for t in cfbd_teams}
teams = []
for tid in sorted(now_ids, key=int):
    r = tinfo.get((tid, NOW))
    c = cft.get(tid, {})
    loc = c.get("location") or {}
    color = (r.color if r and isinstance(r.color, str) else None) or c.get("color")
    color = "#" + color.lstrip("#") if color and re.fullmatch(r"#?[0-9a-fA-F]{6}", color) else None
    name = (r.school or r.location) if r else c.get("school")
    if not name:
        continue
    cc = cur_coach(tid, NOW)
    row = {"id": f"fb:{tid}", "sport": "football", "name": name, "nickname": (r.mascot or r.name) if r else c.get("mascot"),
           "abbr": r.abbreviation if r else c.get("abbreviation"), "conference": (r.cfbd_conference or r.conference_short_name) if r else c.get("conference"),
           "level": tlevel(tid, NOW), "city": (r.city or r.venue_city) if r else loc.get("city"), "state": (r.state or r.venue_state) if r else loc.get("state"),
           "color": color, "coach": None, "coach_since": None, "coach_changed": None, "coach_note": None, "coach_src": None,
           "coach_as_of": None, "src": "sdv", "as_of": asof("espn_cfb_teams__cfb_teams")}
    if cc:
        years = [y for y in range(2020, NOW + 1) if any(x[0] == cc[0] for x in coach.get((tid, y), []))]
        note = f"{cc[0]} is listed as head coach" + (f", hired {day(cc[1])}." if cc[1] else ".")
        others = [x for x in coach[(tid, NOW)] if x[0] != cc[0]]
        if others:
            note = note[:-1] + "; " + " and ".join(f"{o[0]} is listed for {o[2]} games" for o in others) + " this season."
        ch = changed(tid, NOW)
        row.update(coach=cc[0], coach_since=int(cc[1][:4]) if cc[1] else min(years), coach_changed=None if ch is None else str(ch).lower(),
                   coach_note=note, coach_src="cfbd", coach_as_of=TODAY)
    teams.append(row)
teams = pd.DataFrame(teams)
have_team = set(teams.id.str[3:])

# portal
cf_map = {}
for t in cfbd_teams:
    for n in t.get("alternateNames") or []:
        cf_map.setdefault(norm(n), str(t["id"]))
for t in sorted(cfbd_teams, key=lambda t: t.get("classification") in ("fbs", "fcs")):
    cf_map[norm(t["school"])] = str(t["id"])
by_key = {}
for r in ro[["key", "team_id", "season", "pid"]].itertuples(index=False):
    by_key.setdefault((r.key, r.team_id, r.season), set()).add(r.pid)
current = set(ro[ro.season == NOW].pid)
portal, dedupe = [], set()
for cyc in range(2021, 2028):
    for i, e in enumerate(json.load(open(f"{RAW}/cfbd_portal_{cyc}.json"))):
        name = " ".join(x for x in (e.get("firstName"), e.get("lastName")) if x).strip()
        if not name:
            continue
        o, d = cf_map.get(norm(e.get("origin"))), cf_map.get(norm(e.get("destination"))) if e.get("destination") else None
        when = (pd.Timestamp(e["transferDate"]).tz_convert("America/Chicago").date().isoformat()) if e.get("transferDate") else None
        k = (cyc, norm(name), e.get("origin"), e.get("destination"), when)
        if k in dedupe:
            continue
        dedupe.add(k)
        pid = None
        for s in (cyc - 1, cyc - 2):
            hit = by_key.get((norm(name), o, s))
            if hit:
                pid = next(iter(hit)) if len(hit) == 1 else None
                break
        portal.append({"cycle": cyc, "i": i, "pid": pid, "name": name, "pos": GROUP.get(e.get("position"), e.get("position")),
                       "o": o, "oname": e.get("origin"), "d": d, "dname": e.get("destination"), "entered": when})
pt = pd.DataFrame(portal).astype(object)
pt = pt.where(pt.notna(), None)
pt["cycle"] = pt.cycle.astype(int)

# players
last = ro[ro.season == NOW]
latest = {}
for r in pt[(pt.cycle == 2027) & pt.pid.notna()].sort_values("entered", na_position="first").itertuples():
    latest[r.pid] = r
prev_row = ro[ro.season == NOW - 1].set_index("pid")[["gp", "gs"]].to_dict("index")
first_cover = {"fbs": 2020, "fcs": 2021}
players = []
for r in last.itertuples():
    h = sorted(hist[r.pid], key=lambda x: x.season)
    seasons = [x.season for x in h]
    moves = sum(1 for x, y in zip(h, h[1:]) if x.team_id != y.team_id)
    f0 = h[0]
    unsure = f0.season <= first_cover.get(f0.division, 2021) or (f0.season < NOW and f0.cls != "FR") or (f0.season == NOW and r.cls != "FR")
    left = None if unsure else max(0, 5 - (NOW + 1 - f0.season))
    note = None if unsure else f"First seen on a four-year roster in {f0.season}; counting five years from then leaves {left} after {NOW}."
    facts = {}

    def fact(k, src, when, also=None):
        facts[k] = {"src": src, "as_of": when, **({"also": also} if also else {})}

    sd, na = asof("espn_cfb_rosters__cfb_rosters"), asof("ncaa_mfb_rosters__ncaa_mfb_rosters")
    vals = {}
    for k, n, e, lo, hi in (("height", r.ht, num(r.height), 60, 84), ("weight", r.wt, num(r.weight), 140, 450)):
        n = int(n) if pd.notna(n) and lo <= n <= hi else None
        e = int(round(e)) if pd.notna(e) and lo <= e <= hi else None
        # Far apart means one of the two is a typing error: keep the one that is usual at his position, and show the other.
        if n is not None and e is not None and abs(n - e) >= (5 if k == "height" else 60):
            mid = USUAL[k].get(GROUP.get(r.position_abbreviation, ""), n)
            if abs(e - mid) < abs(n - mid):
                vals[k] = e
                fact(k, "sdv", sd, {"src": "ncaa", "v": n})
                continue
        vals[k] = n if n is not None else e
        if n is not None:
            fact(k, "ncaa", na, {"src": "sdv", "v": e} if e is not None and e != n else None)
        elif e is not None:
            fact(k, "sdv", sd)
    city = state = None
    if isinstance(r.hometown, str) and r.hometown.strip(" ,-"):
        city, _, state = (x.strip() for x in r.hometown.partition(","))
        fact("home_city", "ncaa", na)
    elif isinstance(r.cfbd_home_city, str):
        city, state = r.cfbd_home_city, r.cfbd_home_state
        fact("home_city", "sdv", sd)
    if state:
        fact("home_state", facts["home_city"]["src"], facts["home_city"]["as_of"])
    hs = r.high_school if isinstance(r.high_school, str) and r.high_school.strip(" -") else None
    if hs:
        fact("high_school", "ncaa", na)
    if isinstance(r.cls, str):
        fact("cls", "ncaa" if r.player_class in CLS else "sdv", na if r.player_class in CLS else sd)
    jersey = r.jersey if isinstance(r.jersey, str) else None
    for k, v in (("jersey", jersey), ("pos", r.pos)):
        if isinstance(v, str):
            fact(k, "sdv", sd)
    pos = r.pos if isinstance(r.pos, str) else None
    gp = int(r.gp) if pd.notna(r.gp) else None
    if gp is not None:
        fact("gp", "sdv", asof("espn_cfb_player_box__player_box"))
    key, label = MAIN.get(pos, (None, None))
    val = None
    if pos == "OL":
        v = prev_row.get(r.pid, {}).get("gs")
        if v is not None and pd.notna(v):
            val, label = v, f"Games started in {NOW - 1}"
            fact("stat_value", "ncaa", asof("ncaa_mfb_rosters__ncaa_mfb_rosters", NOW - 1))
    elif key:
        val = next((s["v"] for s in stat_list(r.pid, NOW, pos, gp, None) if s["k"] == key), None)
        if val is not None:
            fact("stat_value", "sdv", asof("espn_cfb_player_box__player_box"))
    e = latest.get(r.pid)
    status, sdate, ssrc, did, dname = "rostered", None, None, None, None
    if e is not None:
        status = "moved" if e.dname else "portal"
        sdate, ssrc = e.entered, "cfbd"
        did, dname = (f"fb:{e.d}" if e.d in have_team else None), e.dname
        fact("status", "cfbd", TODAY)
    parts = r.name.split()
    players.append({"id": f"fb:{r.pid}", "sport": "football", "name": r.name, "first": r.first_name or parts[0], "last": r.last_name or parts[-1],
                    "team_id": f"fb:{r.team_id}", "pos": pos, "pos_raw": r.position_abbreviation if r.position_abbreviation != "-" else r.position_ncaa,
                    "cls": r.cls if isinstance(r.cls, str) else None, "height": vals["height"], "weight": vals["weight"], "home_city": city or None,
                    "home_state": state or None, "high_school": hs, "jersey": jersey, "seasons": len(seasons), "moves": moves, "clock_left": left,
                    "clock_note": note, "status": status, "status_date": sdate, "status_src": ssrc, "dest_team_id": did, "dest_name": dname,
                    "gp": gp, "gs": None, "stat_key": key if val is not None else None, "stat_label": label if val is not None else None,
                    "stat_value": val, "stat_rank": None, "stat_of": None, "facts": json.dumps(facts),
                    "_w": (prev_row.get(r.pid, {}).get("gs"), gp, len(seasons))})
pl = pd.DataFrame(players)
# sort_weight: starts (last full season), then games, then seasons
pl["sort_weight"] = [int(np.nan_to_num(float(a or 0))) * 10000 + int(b or 0) * 100 + c for a, b, c in pl._w]
lv = dict(zip(teams.id, teams.level))
pl["_lv"] = pl.team_id.map(lv)
pl["stat_value"] = num(pl.stat_value)
ok = pl.stat_value > 0
g = pl[ok].groupby(["pos", "_lv"]).stat_value
rank, of = g.rank(method="min", ascending=False), g.transform("size")
pl.loc[ok, "stat_rank"] = rank
pl.loc[ok, "stat_of"] = [f"{int(a)} of {int(b)}" for a, b in zip(rank, of.loc[rank.index])]
have_player = set(pl.id.str[3:])

# seasons
seasons_out = []
for r in ro[ro.pid.isin(have_player)].sort_values(["pid", "season"]).itertuples():
    gp = int(r.gp) if pd.notna(r.gp) else None
    gs = int(r.gs) if pd.notna(r.gs) else None
    stats = stat_list(r.pid, r.season, r.pos if isinstance(r.pos, str) else None, gp, gs)
    seasons_out.append({"player_id": f"fb:{r.pid}", "season": r.season, "label": str(r.season), "team_id": f"fb:{r.team_id}",
                        "team_name": tname(r.team_id, r.season) or r.team_location, "level": tlevel(r.team_id, r.season),
                        "cls": r.cls if isinstance(r.cls, str) else None, "gp": gp, "gs": gs, "stats": json.dumps(stats),
                        "src": "sdv", "as_of": asof("espn_cfb_rosters__cfb_rosters", r.season)})
se = pd.DataFrame(seasons_out)

po = pd.DataFrame({
    "id": [f"fbp:{r.cycle}:{r.i}" for r in pt.itertuples()], "sport": "football", "cycle": pt.cycle,
    "player_id": [f"fb:{p}" if p in have_player else None for p in pt.pid], "name": pt["name"], "pos": pt.pos,
    "origin_team_id": [f"fb:{t}" if t in have_team else None for t in pt.o], "origin_name": pt.oname,
    "dest_team_id": [f"fb:{t}" if t in have_team else None for t in pt.d], "dest_name": pt.dname,
    "entered": pt.entered, "src": "cfbd", "as_of": TODAY})

# needs: team x position, inputs known before the window
ro["prev_gs"] = [None] * len(ro)
gsmap = {(p, s): v for p, s, v in zip(ro.pid, ro.season, ro.gs) if pd.notna(v)}
ro["prev_gs"] = [gsmap.get((p, s - 1), 0.0) for p, s in zip(ro.pid, ro.season)]
ydmap = {"QB": pas, "RB": rus, "WR": rec, "TE": rec}
ro["yds"] = [max(0.0, float(np.nan_to_num(ydmap[p].get((i, s), {}).get("yards", 0.0)))) if p in ydmap else 0.0
             for i, s, p in zip(ro.pid, ro.season, ro.pos)]
win = pt[[bool(e) and f"{c - 1}-08-01" <= e <= f"{c}-02-28" for e, c in zip(pt.entered, pt.cycle)]]
took = win[win.d.notna()].groupby(["d", "pos", "cycle"]).size().to_dict()
took_all = win[win.d.notna()].groupby(["d", "cycle"]).size().to_dict()

sen = ro.cls.isin(["SR", "GR"])
ro["sr"] = sen.astype(int)
ro["fr"] = (ro.cls == "FR").astype(int)
ro["sr_gs"] = ro.prev_gs.where(sen, 0)
ro["ret_gs"] = ro.prev_gs.where(~sen, 0)
ro["ret_reg"] = ((~sen) & (ro.prev_gs >= 6)).astype(int)
ro["sr_reg"] = (sen & (ro.prev_gs >= 6)).astype(int)
ro["sr_yds"] = ro.yds.where(sen, 0)
u = ro[ro.pos.isin(POS_NEED) & (ro.season >= 2021)].groupby(["team_id", "season", "pos"]).agg(
    n=("pid", "size"), sr=("sr", "sum"), fr=("fr", "sum"), sr_gs=("sr_gs", "sum"), ret_gs=("ret_gs", "sum"), ret_reg=("ret_reg", "sum"),
    sr_reg=("sr_reg", "sum"), yds=("yds", "sum"), sr_yds=("sr_yds", "sum")).reset_index()
u["level"] = [tlevel(t, s) for t, s in zip(u.team_id, u.season)]
u = u[u.level.notna()].copy()
u["cycle"] = u.season + 1
u["left"] = u.n - u.sr
u["sr_share"] = u.sr_yds / u.yds.where(u.yds > 0)
u["sr_share"] = u.sr_share.fillna(0)
u["changed"] = [1 if changed(t, s) else 0 for t, s in zip(u.team_id, u.season)]
u["prior"] = [took.get((t, p, c - 1), 0) for t, p, c in zip(u.team_id, u.pos, u.cycle)]
u["prior2"] = [took.get((t, p, c - 2), 0) for t, p, c in zip(u.team_id, u.pos, u.cycle)]
u["prior_all"] = [took_all.get((t, c - 1), 0) for t, c in zip(u.team_id, u.cycle)]
u["got"] = [took.get((t, p, c), 0) for t, p, c in zip(u.team_id, u.pos, u.cycle)]
u["p4"] = (u.level == "Power Four").astype(int)
u["fcs"] = (u.level == "FCS").astype(int)
u["rule"] = u.sr_reg > 0
X = ["n", "sr", "fr", "left", "sr_gs", "ret_gs", "ret_reg", "sr_reg", "sr_share", "changed", "prior", "prior2", "prior_all", "p4", "fcs"]
TRAIN, TEST = [2022, 2023, 2024, 2025], 2026
NEXT = 2027


def fit(d):
    sc = StandardScaler().fit(d[X])
    return sc, LogisticRegression(C=0.3, max_iter=2000).fit(sc.transform(d[X]), d.y)


needs, back, pooled = [], [], {"named": 0, "hits": 0, "rn": 0, "rh": 0, "y": 0, "tot": 0}
allmiss = []
for pos in POS_NEED:
    d = u[u.pos == pos].copy()
    tr = d[d.cycle.isin(TRAIN)]
    def target(cycle):
        got = d[d.cycle == cycle].got
        return min(range(1, 7), key=lambda n: abs((got >= n).mean() - 0.25))

    N = target(TEST - 1)
    d["y"] = (d.got >= N).astype(int)
    tr, te = d[d.cycle.isin(TRAIN)], d[d.cycle == TEST].copy()
    sc, mod = fit(tr)
    te["p"] = mod.predict_proba(sc.transform(te[X]))[:, 1]
    k = int(te.rule.sum())
    named = te.sort_values(["p", "team_id"], ascending=[False, True]).head(k)
    hits, rh, base = int(named.y.sum()), int(te[te.rule].y.sum()), float(te.y.mean())
    misses = []
    wrong = [(r, f"Named by the model (top {k}), but took {int(r.got)} at {pos}; {N} or more was the mark.") for r in named[named.y == 0].head(3).itertuples()]
    wrong += [(r, f"Not named, but took {int(r.got)} transfers at {pos}.")
              for r in te[(te.y == 1) & ~te.team_id.isin(named.team_id)].sort_values(["got", "p"], ascending=[False, True]).head(2).itertuples()]
    for r, why in wrong:
        misses.append({"team": tname(r.team_id, TEST - 1), "why": why})
    allmiss += misses[:1] + misses[-1:]
    on = f"window after the {TEST - 1} season, {len(te)} teams; target: {N} or more transfers at {pos}"
    trained = f"windows after the {TRAIN[0] - 1} to {TRAIN[-1] - 1} seasons"
    verdict = (f"The model was right on {hits} of {k} named teams, the simple rule on {rh} of {k}; taking any team at random, {base:.0%}. " +
               ("It does not beat the simple rule." if hits <= rh else "It beats the simple rule, and is still often wrong."))
    back.append({"sport": "football", "pos": pos, "tested_on": on, "trained_on": trained, "teams_named": k, "hits": hits,
                 "rule_named": k, "rule_hits": rh, "base_rate": round(base, 3), "note": verdict, "misses": json.dumps(misses)})
    for key, v in (("named", k), ("hits", hits), ("rn", k), ("rh", rh), ("y", int(te.y.sum())), ("tot", len(te))):
        pooled[key] += v
    # this year, model refit on every finished window
    N = target(TEST)
    d["y"] = (d.got >= N).astype(int)
    sc, mod = fit(d[d.cycle.isin(TRAIN + [TEST])])
    nx = d[(d.cycle == NEXT) & d.team_id.isin(have_team)].copy()
    Z = sc.transform(nx[X])
    nx["p"] = mod.predict_proba(Z)[:, 1]
    contrib = Z * mod.coef_[0]
    nx["row"] = range(len(nx))
    top_n = round(len(nx) / 4)
    sure = round(top_n * hits / k)
    for i, r in enumerate(nx.sort_values(["p", "team_id"], ascending=[False, True]).head(top_n).itertuples()):
        w = POS_WORD[pos]
        ws = w if r.n == 1 else ("offensive linemen" if pos == "OL" else "defensive linemen" if pos == "DL" else "safeties" if pos == "S" else w + "s")
        text = {
            "sr": f"{r.sr} of the {r.n} {ws} on the {NOW} roster {'is listed as a senior' if r.sr == 1 else 'are listed as seniors'}.",
            "sr_gs": f"Seniors in this group made {int(r.sr_gs)} of its {int(r.sr_gs + r.ret_gs)} starts in {NOW - 1}.",
            "sr_share": f"Seniors gained {r.sr_share:.0%} of this group's {dict(QB='passing', RB='rushing').get(pos, 'receiving')} yards in {NOW}.",
            "ret_gs": f"The players below senior class made {int(r.ret_gs)} starts in {NOW - 1}.",
            "left": f"{int(r.left)} {ws if r.left != 1 else w} on the roster {'is' if r.left == 1 else 'are'} listed below senior class.",
            "prior": f"The team took {r.prior} transfers at this position in the window a year ago.",
            "prior_all": f"The team took {r.prior_all} transfers in all in the window a year ago.",
            "changed": "The head coach changed this season.",
        }
        good = {"sr": r.sr > 0, "sr_gs": r.sr_gs > 0, "sr_share": r.sr_share > 0, "ret_gs": True, "left": False, "prior": r.prior > 0,
                "prior_all": r.prior_all > 0, "changed": r.changed == 1}
        order = sorted(text, key=lambda f: -contrib[r.row, X.index(f)])
        why = [text[f] for f in order if good[f] and contrib[r.row, X.index(f)] > 0][:3]
        if text["sr"] not in why:
            why = (why + [text["sr"]])[-3:]
        needs.append({"team_id": f"fb:{r.team_id}", "sport": "football", "pos": pos, "rank": i + 1, "band": "likely" if i < sure else "possible",
                      "reasons": json.dumps(why), "facts": json.dumps({f: round(float(getattr(r, f)), 3) for f in X if f not in ("p4", "fcs")} | {"target_transfers": N}),
                      "next_window": WINDOW})
note = (f"Over all positions the model was right on {pooled['hits']} of {pooled['named']} named ({pooled['hits'] / pooled['named']:.0%}), "
        f"the simple rule (a senior who started 6 or more games the season before) on {pooled['rh']} of {pooled['rn']} "
        f"({pooled['rh'] / pooled['rn']:.0%}); any team at random {pooled['y'] / pooled['tot']:.0%}. " +
        ("It does not beat the simple rule." if pooled["hits"] <= pooled["rh"] else "It beats the simple rule, but most named teams still did not reach the mark."
         if pooled["hits"] * 2 < pooled["named"] else "It beats the simple rule, and is still often wrong."))
back.append({"sport": "football", "pos": "all", "tested_on": f"window after the {TEST - 1} season, nine positions",
             "trained_on": f"windows after the {TRAIN[0] - 1} to {TRAIN[-1] - 1} seasons", "teams_named": pooled["named"], "hits": pooled["hits"],
             "rule_named": pooled["rn"], "rule_hits": pooled["rh"], "base_rate": round(pooled["y"] / pooled["tot"], 3), "note": note,
             "misses": json.dumps(allmiss[:5])})

# move-up: what happened after a change of school, seasons with full totals only (through 2025)
main_key = {p: k for p, (k, _) in MAIN.items()}
rows = {(r.pid, r.season): r for r in ro.itertuples()}
mv = []
for pid, h in hist.items():
    h = sorted(h, key=lambda x: x.season)
    for i in range(1, len(h)):
        a_, b_ = h[i - 1], h[i]
        if a_.team_id == b_.team_id or b_.season != a_.season + 1 or b_.season >= NOW:
            continue
        x, y = rows[(pid, a_.season)], rows[(pid, b_.season)]
        fl, tl = tlevel(x.team_id, x.season), tlevel(y.team_id, y.season)
        if not fl or not tl or pd.isna(x.gs) or pd.isna(y.gs) or pd.isna(x.gp) or pd.isna(y.gp) or not isinstance(y.pos, str):
            continue
        again = i + 1 < len(h) and h[i + 1].team_id != b_.team_id
        diff = (y.gs - x.gs) or (y.gp - x.gp) / 3
        out = "left_again" if again else "played_more" if diff >= 1 else "played_less" if diff <= -1 else "same"

        def mainv(z):
            k = main_key.get(y.pos)
            if not k or y.pos == "OL":
                return np.nan
            return next((s["v"] for s in stat_list(pid, z.season, y.pos, None, None) if s["k"] == k), np.nan)

        mv.append((y.pos, fl, tl, out, x.gp, x.gs, mainv(x), y.gp, y.gs, mainv(y), b_.season))
mv = pd.DataFrame(mv, columns=["pos", "fl", "tl", "out", "gp0", "gs0", "m0", "gp1", "gs1", "m1", "season"])
years = f"moves made before the {mv.season.min()} to {mv.season.max()} seasons"
LV = ["Power Four", "Group of Six", "FCS"]
up = []
for pos in POS_NEED + ["K", "all"]:
    for fl in LV:
        for tl in LV:
            d = mv[(mv.fl == fl) & (mv.tl == tl) & ((mv.pos == pos) if pos != "all" else True)]
            n = len(d)
            if n < 10:
                out, plain = {}, "Not enough players to say."
            else:
                c = {k: int((d.out == k).sum()) for k in ("played_more", "same", "played_less", "left_again")}

                def med(s):
                    s = s.dropna()
                    return None if len(s) < 10 else float(s.median())

                out = {"counts": c, "before": {"games": med(d.gp0), "starts": med(d.gs0), "main": med(d.m0) if pos != "all" else None},
                       "after": {"games": med(d.gp1), "starts": med(d.gs1), "main": med(d.m1) if pos != "all" else None}}
                plain = (f"Of {n} players, {c['played_more']} played more the next season, {c['same']} about the same, "
                         f"{c['played_less']} less, and {c['left_again']} changed school again.")
            up.append({"sport": "football", "pos": pos, "from_level": fl, "to_level": tl, "n": n, "outcomes": json.dumps(out), "plain": plain, "years": years})
up = pd.DataFrame(up)

# insights
ins = []


def add(key, title, data, src="cfbd", as_of=TODAY):
    ins.append({"sport": "football", "key": key, "title": title, "data": json.dumps(data), "src": src, "as_of": as_of})


cur, prv = pt[(pt.cycle == 2027) & pt.entered.notna()], pt[(pt.cycle == 2026) & pt.entered.notna()]
cut_now, cut_prev = TODAY, "2025-12-28"


def series(d, start, end):
    n = d[(d.entered >= start) & (d.entered <= end)].entered.value_counts()
    total, out = int((d.entered < start).sum()), []
    for x in pd.date_range(start, end).strftime("%Y-%m-%d"):
        total += int(n.get(x, 0))
        out.append({"date": x, "n": int(n.get(x, 0)), "total": total})
    return out


add("entries_by_day", "Portal entries day by day, this cycle and last", {"this": series(cur, "2026-09-01", cut_now), "last": series(prv, "2025-09-01", "2026-02-15")})
pc, pp = cur[cur.entered <= cut_now].pos.value_counts(), prv[prv.entered <= cut_prev].pos.value_counts()
pa = prv.pos.value_counts()
add("by_pos", "Entries by position", {"rows": [{"pos": p, "this": int(pc.get(p, 0)), "last_same_date": int(pp.get(p, 0)), "last_total": int(pa.get(p, 0))}
                                              for p in POS_NEED + ["K", "P", "LS", "ATH"]], "same_date": "December 28", "note": "Few entries a year ago carry a date before January, so the same-date figures are far below last year's totals."})
conf = dict(zip(teams.id.str[3:], teams.conference))
lev = dict(zip(teams.id.str[3:], teams.level))
done = pt[(pt.cycle == 2026) & pt.d.notna()]
ci, co = done.d.map(conf).value_counts(), done.o.map(conf).value_counts()
add("by_conf_net", "Players in and out by conference, last full cycle", {"cycle": 2026, "note": "Conferences as they are this season; only entries with a new school recorded.",
    "rows": [{"conference": c, "in": int(ci.get(c, 0)), "out": int(co.get(c, 0)), "net": int(ci.get(c, 0) - co.get(c, 0))}
             for c in sorted(set(ci.index) | set(co.index))]})
add("days_to_commit", "Days from entry to a new school", {"available": False, "plain": "The source gives the day a player entered, not the day he chose a school."})
p26 = pt[pt.cycle == 2026]
fl_ = p26.o.map(lev).fillna("Other")
tl_ = p26.d.map(lev).where(p26.d.notna() | p26.dname.notna()).fillna("Other").where(p26.dname.notna(), "No school recorded")
add("flow_levels", "Where players went, by level, last full cycle", {"cycle": 2026, "rows": [{"from": a, "to": b, "n": int(n)} for (a, b), n in
    pd.DataFrame({"a": fl_, "b": tl_}).value_counts().items()]})
add("totals", "Totals", {"this_cycle_entries": int(len(pt[pt.cycle == 2027])), "this_cycle_with_school": int(pt[pt.cycle == 2027].dname.notna().sum()),
    "last_cycle_same_date": int((prv.entered <= cut_prev).sum()), "last_cycle_entries": int((pt.cycle == 2026).sum()),
    "last_cycle_with_school": int(p26.dname.notna().sum()), "players": int(len(pl)), "teams_with_rosters": int(pl.team_id.nunique()), "next_window": WINDOW})

# write
INT = {"coach_since", "height", "weight", "seasons", "moves", "clock_left", "gp", "gs", "stat_rank", "sort_weight", "season", "cycle", "rank", "n"}
tables = {"r_teams": teams, "r_players": pl.drop(columns=["_w", "_lv"]), "r_seasons": se, "r_portal": po, "r_needs": pd.DataFrame(needs),
          "r_backtest": pd.DataFrame(back), "r_moveup": up, "r_insights": pd.DataFrame(ins)}
os.makedirs(OUT, exist_ok=True)
for name, d in tables.items():
    d = d.copy()
    for c in d.columns:
        if c in INT:
            d[c] = num(d[c]).round().astype("Int64")
        elif d[c].dtype == object:
            d[c] = d[c].map(lambda v: None if isinstance(v, str) and v.strip() in ("", "None", "nan", "NaN", "null") else v)
    if "stat_value" in d:
        d["stat_value"] = d.stat_value.map(lambda v: "" if pd.isna(v) else f"{v:g}")
    d.to_csv(f"{OUT}/{name}.csv", index=False)

# checks
lines = ["ROWS"] + [f"  {n}: {len(d)}" for n, d in tables.items()]
lines.append("SHARE OF PLAYERS WITH (all / fbs / fcs)")
isf = pl._lv == "FCS"
for c in ("height", "weight", "cls", "home_city", "high_school", "stat_value", "pos", "clock_left", "gp"):
    s = pl[c].notna()
    lines.append(f"  {c}: {s.mean():.1%} / {s[~isf].mean():.1%} / {s[isf].mean():.1%}")
lines.append(f"duplicate player ids: {int(pl.id.duplicated().sum())}")
lines.append(f"players whose team is not in r_teams: {int((~pl.team_id.isin(teams.id)).sum())}")
lines.append(f"ncaa: roster rows matched {ro[ro.season == NOW].player_class.notna().mean():.1%} (2026); team map {len(best[best.season == NOW])} teams")
odd = best[(best.season == NOW) & np.array([norm(a).split()[0] != norm(tname(b, NOW) or "?").split()[0] for a, b in zip(best.team_name, best.team_id)], dtype=bool)]
lines.append("  team names that differ (ncaa -> espn, shared names): " + "; ".join(f"{a} -> {tname(b, NOW)} ({c})" for a, b, c in zip(odd.team_name, odd.team_id, odd.n)))
lines.append("portal matched to a player (cycle: matched to any roster / player_id filled / rows)")
for c, d in pt.groupby("cycle"):
    lines.append(f"  {c}: {d.pid.notna().mean():.1%} / {d.pid.isin(have_player).mean():.1%} / {len(d)}")
lines.append("player status: " + str(pl.status.value_counts().to_dict()))
lines.append("10 random portal matches (entry | roster row)")
pn = pl.set_index("id")
for r in po[po.player_id.notna()].sample(10, random_state=7).itertuples():
    p = pn.loc[r.player_id]
    lines.append(f"  {r.cycle} {r.name} {r.pos} {r.origin_name}->{r.dest_name} | {p['name']} {p.pos} now {teams.set_index('id').loc[p.team_id, 'name']}")
lines.append("TEN PLAYERS (top of the main numbers) with every source row")
top = pd.concat([pl[(pl.pos == p) & (pl._lv == "Power Four")].nlargest(2, "stat_value") for p in ("QB", "RB", "WR", "LB", "K")])
for r in top.itertuples():
    i = r.id[3:]
    s = ro[(ro.pid == i) & (ro.season == NOW)].iloc[0]
    lines.append(f"  {r.name} ({tname(s.team_id, NOW)}) out: {r.pos} {r.cls} {r.height}in {r.weight}lb {r.stat_label}={r.stat_value:g} {r.stat_of} | "
                 f"espn {s.position_abbreviation} {s.experience_abbreviation} {s.height} {s.weight} | ncaa {s.player_class} {s.ht} {s.wt}")
lines.append("KNOWN PLAYERS, output row then ESPN and NCAA rows")
for name in ("Gunner Stockton", "Julian Sayin", "Arch Manning", "Jeremiah Smith", "Dante Moore", "LaNorris Sellers", "CJ Carr", "Ahmad Hardy",
             "Sam Leavitt", "Trinidad Chambliss"):
    for r in pl[(pl["name"] == name) & (pl._lv == "Power Four")].itertuples():
        s = ro[(ro.pid == r.id[3:]) & (ro.season == NOW)].iloc[0]
        lines.append(f"  {name} ({tname(s.team_id, NOW)}) {r.pos} {r.cls} {r.height}in {r.weight}lb {r.stat_value:g} gp={r.gp} moves={r.moves} {r.status} | "
                     f"espn {s.position_abbreviation} {s.experience_abbreviation} {s.height} {s.weight} | ncaa {s.player_class} {s.ht} {s.wt}")
blob = "".join(open(f"{OUT}/{n}.csv").read() for n in tables)
lines.append(f"cells that are 'nan' or 'None': {len(re.findall(r'(?m)(?:^|,)(?:nan|None)(?=,|$)', blob))}; players without name: {int(pl['name'].isna().sum())}")
lines.append(f"newest dates: portal entry {pt.entered.max()}; rosters {asof('espn_cfb_rosters__cfb_rosters')}; box {asof('espn_cfb_player_box__player_box')}; ncaa {asof('ncaa_mfb_rosters__ncaa_mfb_rosters')}")
lines.append("BACKTEST (pos named hits rule_hits base)")
lines += [f"  {b['pos']} {b['teams_named']} {b['hits']} {b['rule_hits']} {b['base_rate']}" for b in back]
open(f"{OUT}/CHECK.txt", "w").write("\n".join(lines) + "\n")
print("\n".join(lines))
