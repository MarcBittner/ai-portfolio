#!/usr/bin/env python
"""Basketball tables for the transfer-portal demo. Reads F/data/raw, writes F/data/out/basketball.

Sources: SportsDataverse (sdv: ESPN rosters, statistics, standings, coaches; ncaa: stats.ncaa.org rosters),
CC-BY-4.0; CollegeBasketballData.com (cbbd: portal entries, rosters). Season 2027 = 2026-27.
Never written: headshots, logos, birth dates, injuries, ratings, betting, any guess about a named player.

Levels: High major = ACC, Big Ten, Big 12, SEC, Big East (and the Pac-12 up to 2023-24);
Mid major = A-10, American, Mountain West, West Coast, Missouri Valley, and the Pac-12 since 2024-25;
Low major = every other Division I conference.
"""
import json, os, re, sys, unicodedata, warnings
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

warnings.filterwarnings("ignore", category=FutureWarning)
F = Path(os.environ["DATA_HOME"])
RAW, OUT = F / "data/raw", F / "data/out/basketball"
OUT.mkdir(parents=True, exist_ok=True)
NOW = 2027
WINDOW = "April 6 to 20, 2027"
TODAY = "2026-12-28"
ESPN_STATS = "espn_mens_college_basketball_player_season_stats__*.parquet"
ESPN_ROSTERS = "espn_mens_college_basketball_rosters__*.parquet"
NCAA = "ncaa_mbb_team_rosters__*.parquet"

idx = json.load(open(F / "data/raw_index.json"))
UPDATED = {e["file"]: e["updated"][:10] for e in idx}
def asof(prefix, season=NOW):
    hit = [v for k, v in UPDATED.items() if k.startswith(prefix) and (season is None or str(season) in k)]
    return max(hit) if hit else TODAY
AS_STATS = asof("player_season_stats")
AS_ROSTER = asof("rosters_")
AS_NCAA = asof("ncaa_mbb")
AS_CBBD = TODAY

def sql(s):
    return duckdb.sql(s).df()

def label(season):
    return f"{season - 1}-{str(season)[2:]}"

def norm(s):
    if not isinstance(s, str):
        return ""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", "", s.replace("-", " "))
    return "".join(w for w in s.split() if w not in ("jr", "sr", "ii", "iii", "iv", "v"))

def txt(v):
    if v is None or (not isinstance(v, str) and pd.isna(v)):
        return None
    v = str(v).strip()
    return None if v.lower() in ("", "nan", "none", "null", "na", "n/a", "-", "--") else v

def group(p):
    p = (txt(p) or "").upper()
    if p in ("G", "PG", "SG", "CG"):
        return "G"
    if p in ("F", "SF", "PF"):
        return "F"
    return "C" if p == "C" else None

HIGH = {"acc", "big_ten", "big_12", "sec", "big_east"}
MID = {"atlantic_10", "american", "mountain_west", "west_coast", "missouri_valley", "pac_12"}
def level_of(conf_name, season):
    n = (conf_name or "").lower()
    if re.search(r"atlantic coast|^acc|big ten|big 12|southeastern|big east", n):
        return "High major"
    if "pac-12" in n:
        return "High major" if season <= 2024 else "Mid major"
    if re.search(r"atlantic 10|american (athletic )?conference|^american$|mountain west|west coast|missouri valley", n):
        return "Mid major"
    return "Low major"

# ---------- teams per season (the standings list Division I only)
std = sql(f"""select distinct season::int season, team_id::int tid, group_name, team_location, team_name,
              team_abbreviation abbr, team_color from '{RAW}/espn_mens_college_basketball_standings__*.parquet'""")
std = std.drop_duplicates(["season", "tid"])
std["conference"] = std.group_name.str.replace(r"\s+Conference$", "", regex=True)
std["level"] = [level_of(g.replace(" Conference", ""), s) for g, s in zip(std.group_name, std.season)]
d1now = set(sql(f"select team_id::int t from '{RAW}/mbb_groups__*{NOW}.parquet' where subdivision_id='mbb:d1'").t)
TL = {(r.season, r.tid): r.level for r in std.itertuples()}
now = std[(std.season == NOW) & std.tid.isin(d1now)]
NAME = {r.tid: r.team_location for r in std.sort_values("season").itertuples()}
LEVEL = dict(zip(now.tid, now.level))
D1 = set(now.tid)

# ---------- cbbd teams and rosters
ct = json.load(open(RAW / "cbbd_teams.json"))
CT = {t["id"]: int(t["sourceId"]) for t in ct if str(t.get("sourceId") or "").isdigit()}
CTI = {int(t["sourceId"]): t for t in ct if str(t.get("sourceId") or "").isdigit()}
cb_player, cb_info, cb_start = {}, {}, {}
for y in range(2022, 2028):
    for t in json.load(open(RAW / f"cbbd_roster_{y}.json")):
        for p in t["players"]:
            if not str(p.get("sourceId") or "").isdigit():
                continue
            aid = int(p["sourceId"])
            cb_player[p["id"]] = aid
            prev = cb_info.get(aid, {})
            h = p.get("hometown") or {}
            cur = {"height": p.get("height"), "weight": p.get("weight"), "city": h.get("city"), "state": h.get("state") or h.get("country")}
            cb_info[aid] = {k: v or prev.get(k) for k, v in cur.items()}
            if p.get("startSeason"):
                cb_start[aid] = min(cb_start.get(aid, 9999), int(p["startSeason"]))

# ---------- ESPN statistics and rosters
WANT = {"gamesPlayed": "gp", "gamesStarted": "gs", "avgPoints": "pts", "avgRebounds": "reb", "avgAssists": "ast",
        "avgMinutes": "min", "fieldGoalPct": "fg", "threePointFieldGoalPct": "tp"}
names = ",".join(f"'{k}'" for k in WANT)
long = sql(f"""select season::int season, athlete_id::bigint aid, team_id::int tid, athlete_display_name pname,
    athlete_position_abbreviation pos, athlete_jersey jersey, team_display_name tname, stat_name, value
    from '{RAW}/{ESPN_STATS}' where stat_name in ({names}) and athlete_id is not null
    qualify row_number() over (partition by season, athlete_id, team_id, stat_name
                               order by (stat_source='espn') desc, category)=1""")
keys = ["season", "aid", "tid"]
meta = long.drop_duplicates(keys)[keys + ["pname", "pos", "jersey", "tname"]]
st = long.pivot_table(index=keys, columns="stat_name", values="value").rename(columns=WANT).reset_index()
for c in WANT.values():
    if c not in st:
        st[c] = np.nan
st = st.merge(meta, on=keys, how="left")
ro = sql(f"""select season::int season, athlete_id::bigint aid, team_id::int tid, full_name pname, first_name, last_name,
    position_abbreviation pos, jersey, height, weight, birth_place_city city, birth_place_state state,
    birth_place_country country, experience_display_value exp from '{RAW}/{ESPN_ROSTERS}'
    where athlete_id is not null""").drop_duplicates(keys)

# every (season, athlete, team) seen
seen = pd.concat([st[keys + ["pname", "pos"]], ro[keys + ["pname", "pos"]]]).drop_duplicates(keys)
seen["k"] = seen.pname.map(norm)

# ---------- NCAA rosters: team names mapped to ESPN ids by shared player names
nc = sql(f"""select season::int season, team, coalesce(clean_name, name) pname, class cls, position pos, ht_inches ht,
    hometown, high_school hs, gp, gs from '{RAW}/{NCAA}'""")
nc["k"] = nc.pname.map(norm)
hits = nc.merge(seen[["season", "tid", "k"]], on=["season", "k"])
votes = hits.groupby(["season", "team", "tid"]).size().reset_index(name="n").sort_values("n", ascending=False)
votes = votes[votes.n >= 3].drop_duplicates(["season", "team"]).drop_duplicates(["season", "tid"])
nc = nc.merge(votes[["season", "team", "tid"]], on=["season", "team"], how="left")
ncm = nc.dropna(subset=["tid"]).drop_duplicates(["season", "tid", "k"], keep=False)
ncm = ncm.assign(tid=ncm.tid.astype(int))
seen = seen.merge(ncm[["season", "tid", "k", "cls", "pos", "ht", "hometown", "hs", "gp", "gs"]].rename(
    columns={"pos": "npos", "gp": "ngp", "gs": "ngs"}), on=["season", "tid", "k"], how="left")
CLS = {"fr": "FR", "so": "SO", "jr": "JR", "sr": "SR", "gr": "GR", "freshman": "FR", "sophomore": "SO", "junior": "JR",
       "senior": "SR", "graduate": "GR", "graduate student": "GR"}
def cls_of(v):
    v = (txt(v) or "").lower().replace("r-", "").replace("rs ", "").rstrip(". ")
    return CLS.get(v)
exp = ro.set_index(keys).exp.to_dict()
seen["cls"] = [cls_of(c) or cls_of(exp.get((s, a, t))) for c, s, a, t in zip(seen.cls, seen.season, seen.aid, seen.tid)]
seen["grp"] = [group(p) or group(n) for p, n in zip(seen.pos, seen.npos)]
seen = seen.merge(st[keys + ["gp", "gs", "pts", "reb", "ast", "min", "fg", "tp"]], on=keys, how="left")
seen["d1"] = [(s, t) in TL for s, t in zip(seen.season, seen.tid)]

# one team per athlete and season: the current roster first, else where he played most
onro = set(map(tuple, ro[keys].values.tolist()))
seen["onro"] = [(s, a, t) in onro for s, a, t in zip(seen.season, seen.aid, seen.tid)]
one = (seen[seen.d1].sort_values(["onro", "gp"], ascending=False, na_position="last")
       .drop_duplicates(["season", "aid"]).sort_values(["aid", "season"]))
one["prev_tid"] = one.groupby("aid").tid.shift()
one["moved_in"] = one.prev_tid.notna() & (one.prev_tid != one.tid)
first_seen = seen.groupby("aid").season.min().to_dict()
for a, s in cb_start.items():
    if a in first_seen:
        first_seen[a] = min(first_seen[a], s)
roster_seasons = one.groupby("aid").season.nunique().to_dict()
n_moves = one.groupby("aid").moved_in.sum().to_dict()

def clock(aid, cls, season):
    first = first_seen.get(aid)
    if first is None:
        return None
    idx_cls = {"FR": 0, "SO": 1, "JR": 2, "SR": 3, "GR": 4}.get(cls)
    if idx_cls is None and season - first == 0:
        return None
    if idx_cls is not None and idx_cls > season - first:
        return None
    return max(0, 5 - (season - first))

# ---------- portal
portal, pm = [], {}
for y in range(2022, 2028):
    for e in json.load(open(RAW / f"cbbd_portal_{y}.json")):
        o, d = e.get("origin") or {}, e.get("destination") or {}
        aid = cb_player.get(e.get("athleteId"))
        name = " ".join(x for x in (txt(e.get("firstName")), txt(e.get("lastName"))) if x)
        if not name:
            continue
        portal.append(dict(id=f"mb:cbbd:{y}:{e['id']}", cycle=y, aid=aid, name=name, pos=txt(e.get("position")),
                           otid=CT.get(o.get("id")), origin_name=txt(o.get("name")), dtid=CT.get(d.get("id")),
                           dest_name=txt(d.get("name")), entered=(e.get("transferDate") or "")[:10] or None,
                           oconf=o.get("conference"), dconf=d.get("conference")))
portal = pd.DataFrame(portal)
for r in portal[(portal.cycle == NOW - 1) & portal.aid.notna()].sort_values("entered").itertuples():
    pm[int(r.aid)] = r

def num(v, lo, hi):
    if isinstance(v, str):
        m = re.match(r"\s*(\d)'\s*(\d+)", v)
        v = int(m[1]) * 12 + int(m[2]) if m else re.sub(r"[^0-9.]", "", v)
    if v is None or (not isinstance(v, str) and pd.isna(v)) or v == "" or not lo <= float(v) <= hi:
        return None
    return int(float(v))

# ---------- players
cur = seen[(seen.season == NOW) & seen.tid.isin(D1)].sort_values(["onro", "gp"], ascending=False).drop_duplicates("aid")
cur_ro = ro[ro.season == NOW].drop_duplicates("aid").set_index("aid").to_dict("index")
old_ro = ro.sort_values("season").groupby("aid")[["height", "weight", "city", "state", "country"]].last().to_dict("index")
jer = st[st.season == NOW].drop_duplicates("aid").set_index("aid").jersey.to_dict()
prev_row = one[one.season < NOW].groupby("aid").tail(1).set_index("aid").tid.to_dict()

players = []
for r in cur.itertuples():
    a, t = int(r.aid), int(r.tid)
    e, old, cb = cur_ro.get(a, {}), old_ro.get(a, {}), cb_info.get(a, {})
    facts = {}
    def pick(field, *opts):
        for v, src, day in opts:
            if v is not None and not (isinstance(v, float) and np.isnan(v)) and v != "":
                facts[field] = {"src": src, "as_of": day}
                return v
        return None
    name = txt(r.pname)
    if not name:
        continue
    first = txt(e.get("first_name")) or name.split(" ", 1)[0]
    last = txt(e.get("last_name")) or (name.split(" ", 1)[1] if " " in name else None)
    pos_raw = txt(r.pos) if group(r.pos) else (txt(r.npos) or txt(r.pos))
    pos = pick("pos", (r.grp, "sdv" if group(r.pos) else "ncaa", AS_ROSTER if group(r.pos) else AS_NCAA))
    cls = pick("cls", (cls_of(r.cls) if isinstance(r.cls, str) else None,
                       "ncaa" if cls_of(exp.get((NOW, a, t))) != r.cls else "sdv", AS_NCAA))
    height = pick("height", (num(e.get("height"), 60, 96), "sdv", AS_ROSTER), (num(r.ht, 60, 96), "ncaa", AS_NCAA),
                  (num(cb.get("height"), 60, 96), "cbbd", AS_CBBD), (num(old.get("height"), 60, 96), "sdv", AS_ROSTER))
    weight = pick("weight", (num(e.get("weight"), 130, 360), "sdv", AS_ROSTER), (num(cb.get("weight"), 130, 360), "cbbd", AS_CBBD),
                  (num(old.get("weight"), 130, 360), "sdv", AS_ROSTER))
    town = txt(r.hometown)
    if town:
        city, _, state = [x.strip() for x in town.partition(",")]
        city, state, src, day = city or None, state or None, "ncaa", AS_NCAA
    elif txt(cb.get("city")):
        city, state, src, day = txt(cb.get("city")), txt(cb.get("state")), "cbbd", AS_CBBD
    else:
        p = e if txt(e.get("city")) else old
        city, state, src, day = txt(p.get("city")), txt(p.get("state")) or txt(p.get("country")), "sdv", AS_ROSTER
    if city:
        facts["home_city"] = {"src": src, "as_of": day}
        if state:
            facts["home_state"] = {"src": src, "as_of": day}
    hs = pick("high_school", (txt(r.hs), "ncaa", AS_NCAA))
    jersey = pick("jersey", (txt(e.get("jersey")), "sdv", AS_ROSTER), (txt(jer.get(a)), "sdv", AS_STATS))
    gp = pick("gp", (num(r.gp, 0, 60), "sdv", AS_STATS), (num(pd.to_numeric(r.ngp, errors="coerce"), 0, 60), "ncaa", AS_NCAA))
    gs = pick("gs", (num(r.gs, 0, 60), "sdv", AS_STATS), (num(pd.to_numeric(r.ngs, errors="coerce"), 0, 60), "ncaa", AS_NCAA))
    value = pick("stat_value", (round(float(r.pts), 1) if pd.notna(r.pts) else None, "sdv", AS_STATS))
    ck = clock(a, cls, NOW)
    fs = first_seen.get(a)
    if ck is None:
        note = "Not worked out: the seasons we can see do not cover his listed class or career."
    else:
        note = f"First seen in {label(fs)}; five years minus {NOW - fs} since then leaves {ck}."
        if fs <= 2020:
            note = f"First seen in {label(fs)} or earlier; at least five years have passed, so 0."
        facts["clock_left"] = {"src": "calc", "as_of": TODAY}
    status, sdate, ssrc, dtid, dname = "rostered", None, facts.get("pos", {}).get("src", "sdv"), None, None
    e26 = pm.get(a)
    by_portal = e26 is not None and e26.dtid == t and e26.otid != t
    pt = prev_row.get(a)
    if by_portal or (pt is not None and pt != t):
        status, dtid, dname, ssrc = "moved", t, NAME.get(t), "calc"
        if by_portal and e26.entered:
            sdate, ssrc = e26.entered, "cbbd"
    moves = int(n_moves.get(a, 0))
    if status == "moved" and pt is None:
        moves += 1
    seasons = int(roster_seasons.get(a, 1))
    players.append(dict(id=f"mb:{a}", sport="basketball", name=name, first=first, last=last, team_id=f"mb:{t}", pos=pos,
        pos_raw=pos_raw, cls=cls, height=height, weight=weight, home_city=city, home_state=state, high_school=hs,
        jersey=jersey, seasons=seasons, moves=moves, clock_left=ck, clock_note=note, status=status, status_date=sdate,
        status_src=ssrc, dest_team_id=f"mb:{dtid}" if dtid else None, dest_name=dname, gp=gp, gs=gs, stat_key="ppg",
        stat_label="Points per game", stat_value=value, stat_rank=None, stat_of=None,
        facts=json.dumps(facts), sort_weight=(gs or 0) * 100000 + (gp or 0) * 100 + seasons, _level=LEVEL[t]))
players = pd.DataFrame(players)
MIN_GP = 3
q = players.stat_value.notna() & (players.gp.fillna(0) >= MIN_GP) & players.pos.notna()
g = players[q].groupby(["pos", "_level"]).stat_value
players.loc[q, "stat_rank"] = g.rank(method="min", ascending=False)
players.loc[q, "stat_of"] = [f"{int(rk)} of {int(n)}" for rk, n in zip(g.rank(method="min", ascending=False), g.transform("size"))]
PID = set(players.id)

# ---------- seasons
tname = seen.drop_duplicates("tid").set_index("tid")
TNAME = st.drop_duplicates("tid").set_index("tid").tname.to_dict()
KEYS = [("pts", "ppg", "Points per game"), ("reb", "rpg", "Rebounds per game"), ("ast", "apg", "Assists per game"),
        ("min", "mpg", "Minutes per game"), ("fg", "fg_pct", "Field goal %"), ("tp", "three_pct", "Three-point %")]
sea = (seen[seen.aid.map(lambda a: f"mb:{a}" in PID)].sort_values(["onro", "gp"], ascending=False, na_position="last")
       .drop_duplicates(["aid", "season"]).sort_values(["aid", "season"]))
seasons_rows = []
for r in sea.itertuples():
    stats = [{"k": k, "label": lb, "v": round(float(getattr(r, c)), 1)} for c, k, lb in KEYS if pd.notna(getattr(r, c))]
    d1 = (r.season, r.tid) in TL
    seasons_rows.append(dict(player_id=f"mb:{r.aid}", season=r.season, label=label(r.season),
        team_id=f"mb:{r.tid}" if r.tid in D1 else None, team_name=NAME.get(r.tid) or txt(TNAME.get(r.tid)),
        level=TL.get((r.season, r.tid)), cls=r.cls if isinstance(r.cls, str) else None,
        gp=int(r.gp) if pd.notna(r.gp) else None, gs=int(r.gs) if pd.notna(r.gs) else None,
        stats=json.dumps(stats), src="sdv", as_of=AS_STATS if stats else AS_ROSTER))
seasons_rows = pd.DataFrame(seasons_rows)
seasons_rows = seasons_rows[seasons_rows.team_name.notna()]

portal_out = portal.assign(
    sport="basketball",
    player_id=[f"mb:{int(a)}" if pd.notna(a) and f"mb:{int(a)}" in PID else None for a in portal.aid],
    origin_team_id=[f"mb:{int(t)}" if pd.notna(t) and int(t) in D1 else None for t in portal.otid],
    dest_team_id=[f"mb:{int(t)}" if pd.notna(t) and int(t) in D1 else None for t in portal.dtid],
    src="cbbd", as_of=AS_CBBD)[["id", "sport", "cycle", "player_id", "name", "pos", "origin_team_id", "origin_name",
                                 "dest_team_id", "dest_name", "entered", "src", "as_of"]]

# ---------- needs: one row per team, position and window; window Y follows season Y
one["out"] = one.cls.isin(["SR", "GR"]) | np.array([first_seen[a] <= s - 4 for a, s in zip(one.aid, one.season)])
taken = one[one.moved_in].groupby(["season", "tid", "grp"]).size()
taken_all = one[one.moved_in].groupby(["season", "tid"]).size()
games = one.groupby(["season", "tid"]).gp.max()
rows = []
for (s, t, p), x in one[one.grp.notna()].groupby(["season", "tid", "grp"]):
    if s < 2021 or (s, t) not in TL:
        continue
    gm = games.get((s, t))
    gm = gm if gm and gm > 0 else 1
    mins = x["min"].fillna(0) * x.gp.fillna(0) / gm
    start = x.gs.fillna(0) / gm
    rows.append(dict(season=s, tid=t, pos=p, level=TL[(s, t)], n=len(x), n_out=int(x.out.sum()),
        min_out=mins[x.out].sum(), min_back=mins[~x.out].sum(), n_back=int((~x.out).sum()),
        start_out=start[x.out].sum(), start_back=start[~x.out].sum(),
        starter_out=int((x.out & (start >= 0.5)).any()),
        took_now=int(taken.get((s, t, p), 0)), took_all=int(taken_all.get((s, t), 0))))
nd = pd.DataFrame(rows).sort_values(["tid", "pos", "season"])
grid = pd.MultiIndex.from_frame(nd[["season", "tid"]].drop_duplicates().assign(k=1).merge(
    pd.DataFrame({"pos": ["G", "F", "C"], "k": 1}), on="k")[["season", "tid", "pos"]])
nd = nd.set_index(["season", "tid", "pos"]).reindex(grid).reset_index()
nd["level"] = [TL[(s, t)] for s, t in zip(nd.season, nd.tid)]
nd = nd.fillna({c: 0 for c in ["n", "n_out", "min_out", "min_back", "n_back", "start_out", "start_back", "starter_out"]})
nd["took_now"] = [int(taken.get(k, 0)) for k in zip(nd.season, nd.tid, nd.pos)]
nd["took_all"] = [int(taken_all.get(k, 0)) for k in zip(nd.season, nd.tid)]
nd["target"] = [int(taken.get((s + 1, t, p), 0)) if (s + 1, t) in TL and s < NOW else np.nan
                for s, t, p in zip(nd.season, nd.tid, nd.pos)]
nd.loc[nd.season >= NOW, "target"] = np.nan
TEST = NOW - 1
by_key = {(s, t, p): v for s, t, p, v in zip(nd.season, nd.tid, nd.pos, nd.took_now)}
def earlier(s, t, p):
    v = [by_key[(y, t, p)] for y in (s - 1, s - 2) if (y, t, p) in by_key]
    return float(np.mean(v)) if v else 0.0
nd["took_before"] = [earlier(s, t, p) for s, t, p in zip(nd.season, nd.tid, nd.pos)]
FEATS = ["took_before", "n", "n_out", "min_out", "min_back", "n_back", "start_out", "start_back", "starter_out", "took_now", "took_all",
         "hi", "mid"]
nd["hi"], nd["mid"] = (nd.level == "High major").astype(int), (nd.level == "Mid major").astype(int)
POSNAME = {"G": "guard", "F": "forward", "C": "center"}
backtest, needs = [], []
def verdict(only_model, only_rule):
    z = (only_model - only_rule) / max(1.0, (only_model + only_rule) ** 0.5)
    if z >= 2:
        return "Naming as many teams as the rule, the model beat it."
    if z > -2:
        return "Naming as many teams as the rule, the model did not clearly beat it."
    return "Naming as many teams as the rule, the model did worse."
tot = dict(om=0, orl=0, same=0, named=0, hits=0, rn=0, rh=0, pos=0, all=0)
allmiss, N_USED, CUT = [], {}, {}
for p in ["G", "F", "C"]:
    d = nd[nd.pos == p]
    learn, test, current = d[(d.season < TEST) & d.target.notna()], d[(d.season == TEST) & d.target.notna()], d[d.season == NOW]
    recent = learn[learn.season == learn.season.max()]
    N = min(range(1, 8), key=lambda n: abs((recent.target >= n).mean() - 0.25))
    N_USED[p] = N
    mu, sd = learn[FEATS].mean(), learn[FEATS].std().replace(0, 1)
    m = LogisticRegression(C=0.3, max_iter=2000).fit((learn[FEATS] - mu) / sd, learn.target >= N)
    test = test.assign(prob=m.predict_proba((test[FEATS] - mu) / sd)[:, 1], y=(test.target >= N).astype(int))
    test = test.sort_values(["prob", "tid"], ascending=[False, True])
    k, rn = round(len(test) / 4), int(test.starter_out.sum())
    top = test.head(k)
    hit, rhit, base = int(top.y.sum()), int(test[test.starter_out == 1].y.sum()), float(test.y.mean())
    by_model = pd.Series(np.arange(len(test)) < rn, index=test.index)
    by_rule = test.starter_out == 1
    same = int(test[by_model].y.sum())
    om, orl = int((by_model & ~by_rule & (test.y == 1)).sum()), int((by_rule & ~by_model & (test.y == 1)).sum())
    share = k / len(test)
    word = POSNAME[p]
    note = (f"Short means the team took {N} or more {word}{'s' if N > 1 else ''} from other Division I teams for the next season. "
            f"The model named {k} teams and {hit} did ({hit / k:.0%}). The simple rule, 'a regular starter runs out of years', "
            f"named {rn} and {rhit} did ({rhit / rn:.0%}). Any team at random: {base:.0%}. "
            f"With the same number of names as the rule, the model was right {same} times. {verdict(om, orl)}")
    miss = []
    for r in top[top.target == 0].head(2).itertuples():
        miss.append({"team": NAME[r.tid], "why": f"Named, but took no {word} from another team."})
    for r in test.tail(len(test) // 2).sort_values(["target", "prob"], ascending=[False, True]).head(2).itertuples():
        miss.append({"team": NAME[r.tid], "why": f"Ranked in the bottom half, then took {int(r.target)} {word}{'s' if r.target != 1 else ''}."})
    allmiss += [miss[0], miss[-1]] if miss else []
    tested = f"Spring {TEST} window ({label(TEST + 1)} rosters)"
    trained = f"Windows of spring {int(learn.season.min())} to {int(learn.season.max())}"
    backtest.append(dict(sport="basketball", pos=p, tested_on=tested, trained_on=trained, teams_named=k, hits=hit,
        rule_named=rn, rule_hits=rhit, base_rate=round(base, 3), note=note, misses=json.dumps(miss[:5])))
    tot["named"] += k; tot["hits"] += hit; tot["rn"] += rn; tot["same"] += same; tot["om"] += om; tot["orl"] += orl; tot["rh"] += rhit; tot["pos"] += int(test.y.sum()); tot["all"] += len(test)

    c = current[current.tid.isin(D1)]
    X = (c[FEATS] - mu) / sd
    c = c.assign(prob=m.predict_proba(X)[:, 1]).sort_values(["prob", "tid"], ascending=[False, True])
    likely = max(1, round(share * len(c)))
    contrib = (X * m.coef_[0]).loc[c.index]
    for rank, r in enumerate(c.head(likely * 2).itertuples(), 1):
        n_out, n_back = int(r.n_out), int(r.n_back)
        ws = f"{word}s"
        text = {
            "out": (f"{n_out} of {int(r.n)} {ws if r.n != 1 else word} {'is' if n_out == 1 else 'are'} in a last season by class or years: "
                    f"{r.min_out:.0f} of the {r.min_out + r.min_back:.0f} {word} minutes per game.") if n_out else None,
            "back": f"No player on this season's roster is listed as a {word}." if not r.n else f"{n_back} {word if n_back == 1 else ws} can return; together they play {r.min_back:.0f} minutes per game.",
            "took": (f"The team brought in {int(r.took_now)} {word if r.took_now == 1 else ws} from other Division I teams this season."
                     if r.took_now else None),
            "all": (f"The team brought in {int(r.took_all)} player{'s' if r.took_all != 1 else ''} from other Division I teams this season, all positions."
                    if r.took_all else None),
            "level": f"{r.level} teams are counted with their own level's habits.",
        }
        part = {"out": ["n_out", "min_out", "start_out", "starter_out"], "back": ["n", "n_back", "min_back", "start_back"],
                "took": ["took_now", "took_before"], "all": ["took_all"], "level": ["hi", "mid"]}
        w = {key: contrib.loc[r.Index, cols].sum() for key, cols in part.items()}
        order = sorted(w, key=w.get, reverse=True)
        reasons = [text[key] for key in order if w[key] > 0 and text[key] and key != "level"]
        for key in ("out", "back", "took", "all"):
            if len(reasons) >= 2:
                break
            if text[key] and text[key] not in reasons:
                reasons.append(text[key])
        needs.append(dict(team_id=f"mb:{r.tid}", sport="basketball", pos=p, rank=rank,
            band="likely" if rank <= likely else "possible", reasons=json.dumps(reasons[:3]),
            facts=json.dumps({"at_position": int(r.n), "last_season": n_out, "returning": n_back,
                              "minutes_last_season_players": round(float(r.min_out), 1),
                              "minutes_returning": round(float(r.min_back), 1), "transfers_this_season": int(r.took_now),
                              "transfers_this_season_all": int(r.took_all), "short_means_at_least": N}),
            next_window=WINDOW))
hit, k, rhit, rn = tot["hits"], tot["named"], tot["rh"], tot["rn"]
backtest.append(dict(sport="basketball", pos="all", tested_on=backtest[0]["tested_on"], trained_on=backtest[0]["trained_on"],
    teams_named=k, hits=hit, rule_named=tot["rn"], rule_hits=rhit, base_rate=round(tot["pos"] / tot["all"], 3),
    note=f"All positions: the model named {k} and {hit} were right ({hit / k:.0%}); the simple rule named {rn} and {rhit} were right "
         f"({rhit / rn:.0%}). With as many names as the rule, the model was right {tot['same']} times. {verdict(tot['om'], tot['orl'])} "
         f"Head coach changes are not used: 2026-27 coaches are not in our sources.",
    misses=json.dumps(allmiss[:5])))

# ---------- what happened to players who moved (season Y to Y+1), complete seasons only
mv = one[one.moved_in & (one.season < NOW)].copy()
prior = one[["aid", "season", "tid", "gp", "gs", "pts", "min"]].rename(columns={c: c + "0" for c in ["gp", "gs", "pts", "min", "tid"]})
prior["season"] += 1
mv = mv.merge(prior, on=["aid", "season"])
mv = mv[mv["min"].notna() & mv.min0.notna()]
nxt = {(a, s): t for a, s, t in zip(one.aid, one.season, one.tid)}
mv["from_level"] = [TL.get((s - 1, int(t))) for s, t in zip(mv.season, mv.tid0)]
mv["to_level"] = [TL.get((s, t)) for s, t in zip(mv.season, mv.tid)]
mv["result"] = [
    "left_again" if nxt.get((a, s + 1), t) != t else
    "played_more" if m1 - m0 > 2 else "played_less" if m1 - m0 < -2 else "same"
    for a, s, t, m1, m0 in zip(mv.aid, mv.season, mv.tid, mv["min"], mv.min0)]
years = f"Moves for the {label(int(mv.season.min()))} to {label(int(mv.season.max()))} seasons"
moveup = []
LV = ["Low major", "Mid major", "High major"]
for p in ["G", "F", "C"]:
    for a in LV:
        for b in LV:
            x = mv[(mv.grp == p) & (mv.from_level == a) & (mv.to_level == b)]
            if len(x) < 10:
                out, plain = {}, "Not enough players to say."
            else:
                vc = x.result.value_counts()
                out = {key: int(vc.get(key, 0)) for key in ["played_more", "same", "played_less", "left_again"]}
                out["before"] = {"games": float(x.gp0.median()), "starts": float(x.gs0.median()), "ppg": round(float(x.pts0.median()), 1)}
                out["after"] = {"games": float(x.gp.median()), "starts": float(x.gs.median()), "ppg": round(float(x.pts.median()), 1)}
                plain = (f"Of {len(x)} {POSNAME[p]}s who went from a {a.lower()} to a {b.lower()} team, {out['played_more']} played more minutes, "
                         f"{out['same']} about the same, {out['played_less']} fewer and {out['left_again']} moved again a year later. "
                         f"Median points per game went from {out['before']['ppg']} to {out['after']['ppg']}.")
            moveup.append(dict(sport="basketball", pos=p, from_level=a, to_level=b, n=len(x), outcomes=json.dumps(out), plain=plain, years=years))

# ---------- insights
ins = []
def add(key, title, data):
    ins.append(dict(sport="basketball", key=key, title=title, data=json.dumps(data), src="cbbd", as_of=AS_CBBD))
a, b = NOW - 1, NOW - 2
def by_day(y):
    s = portal[(portal.cycle == y) & portal.entered.notna()].entered
    before = int((s < f"{y}-03-01").sum())
    days = pd.date_range("2001-03-01", "2001-06-30").strftime("%m-%d")
    counts = s[(s >= f"{y}-03-01") & (s <= f"{y}-06-30")].str[5:].value_counts().reindex(days, fill_value=0)
    return before + counts.cumsum(), counts
(ca, da), (cbb, db) = by_day(a), by_day(b)
add("entries_by_day", f"Portal entries by day, spring {a} against spring {b} (running total)",
    {"cycle": a, "last_cycle": b, "days": [{"day": d, "this": int(ca[d]), "last": int(cbb[d]), "this_new": int(da[d]), "last_new": int(db[d])} for d in ca.index]})
pa, pb = portal[portal.cycle == a], portal[portal.cycle == b]
add("by_pos", "Portal entries by position", {"cycle": a, "last_cycle": b, "rows": [
    {"pos": p, "this": int((pa.pos == p).sum()), "last": int((pb.pos == p).sum())} for p in ["PG", "SG", "CG", "SF", "PF", "F", "G", "C"]
    if (pa.pos == p).sum() or (pb.pos == p).sum()]})
nin, nout = pa.dconf.value_counts(), pa.oconf.value_counts()
add("by_conf_net", f"Transfers in and out by conference, spring {a}", {"cycle": a, "rows": sorted(
    [{"conference": c, "in": int(nin.get(c, 0)), "out": int(nout.get(c, 0)), "net": int(nin.get(c, 0) - nout.get(c, 0))}
     for c in set(nin.index) | set(nout.index)], key=lambda r: (-r["net"], r["conference"]))})
add("days_to_commit", "Days from entry to commitment", {"rows": [], "plain": "Our source gives the entry date only, not the commitment date."})
fl = portal[(portal.cycle == a)]
fl = pd.DataFrame({"f": [TL.get((a, int(t))) if pd.notna(t) else None for t in fl.otid],
                   "t": [TL.get((a + 1, int(t))) if pd.notna(t) else None for t in fl.dtid]}).dropna()
add("flow_levels", f"Where transfers went, by level, spring {a}", {"cycle": a, "rows": [
    {"from": f, "to": t, "n": int(n)} for (f, t), n in fl.groupby(["f", "t"]).size().items()]})
add("totals", "Portal totals", {"cycle": a, "last_cycle": b, "entries": len(pa), "entries_last": len(pb),
    "with_destination": int(pa.dest_name.notna().sum()), "with_destination_last": int(pb.dest_name.notna().sum()),
    "moved_players_on_rosters": int((players.status == "moved").sum()), "next_window": WINDOW})

# ---------- teams
hc = sql(f"select season, team_id::int tid, coach_name, stint_order from '{RAW}/mbb_head_coaches__*.parquet'")
last_season = int(hc.season.max())
HC = hc.sort_values("stint_order").groupby(["season", "tid"]).coach_name.last().to_dict()
since = {}
for t in D1:
    y = last_season
    while HC.get((y - 1, t)) == HC.get((last_season, t)) and (y - 1, t) in HC:
        y -= 1
    since[t] = y
AS_COACH = asof("mbb_head_coaches", None)
teams = []
for r in now.sort_values("team_location").itertuples():
    t = r.tid
    c = CTI.get(t, {})
    color = txt(c.get("primaryColor")) or txt(r.team_color)
    who = HC.get((NOW, t))
    row = dict(id=f"mb:{t}", sport="basketball", name=r.team_location, nickname=r.team_name, abbr=r.abbr,
        conference=txt(c.get("conference")) or r.conference, level=r.level, city=txt(c.get("currentCity")), state=txt(c.get("currentState")),
        color="#" + color.lstrip("#").lower() if color and color.lstrip("#").lower() != "null" else None,
        coach=who, coach_since=since[t] if who and last_season == NOW else None,
        coach_changed=None, coach_note=None, coach_src=None, coach_as_of=None, src="sdv", as_of=asof("standings"))
    if who:
        row.update(coach_changed="true" if HC.get((NOW - 1, t)) not in (None, who) else "false",
                   coach_note=f"Head coach listed for {label(NOW)}.", coach_src="sdv", coach_as_of=AS_COACH)
    elif (last_season, t) in HC:
        row.update(coach_note=f"Head coach for {label(NOW)} is not in our sources yet; in {label(last_season)} it was {HC[(last_season, t)]}.",
                   coach_src="sdv", coach_as_of=AS_COACH)
    teams.append(row)
teams = pd.DataFrame(teams)

# ---------- write
INTS = ["height", "weight", "seasons", "moves", "clock_left", "gp", "gs", "stat_rank", "sort_weight", "coach_since"]
tables = {"r_teams": teams, "r_players": players.drop(columns="_level"), "r_seasons": seasons_rows, "r_portal": portal_out,
          "r_needs": pd.DataFrame(needs), "r_backtest": pd.DataFrame(backtest), "r_moveup": pd.DataFrame(moveup),
          "r_insights": pd.DataFrame(ins)}
for name, df in tables.items():
    df = df.copy()
    for c in df.columns.intersection(INTS):
        df[c] = pd.to_numeric(df[c], errors="coerce").astype("Int64")
    df.to_csv(OUT / f"{name}.csv", index=False)

# ---------- checks
lines = []
say = lines.append
say("rows: " + ", ".join(f"{n} {len(d)}" for n, d in tables.items()))
n = len(players)
cov = {c: players[c].notna().mean() for c in ["pos", "cls", "height", "weight", "home_city", "high_school", "jersey", "clock_left", "stat_value", "stat_rank"]}
say("player coverage: " + ", ".join(f"{k} {v:.1%}" for k, v in cov.items()))
say("weight from cbbd: %d" % players.facts.str.contains('"weight": {"src": "cbbd"').sum())
say("status: " + str(players.status.value_counts().to_dict()) + f", moved with a portal date {players.status_date.notna().sum()}")
say(f"duplicate player ids: {int(players.id.duplicated().sum())}; duplicate portal ids: {int(portal_out.id.duplicated().sum())}; "
    f"players whose team is missing: {int((~players.team_id.isin(teams.id)).sum())}; null names: {int(players.name.isna().sum())}")
bad = sum(int(d.astype(object).isin(["nan", "None", "NaN", "null"]).sum().sum()) for d in tables.values())
say(f"cells reading nan/None/null: {bad}")
say(f"NCAA team names mapped {NOW}: {len(votes[votes.season == NOW])} of {nc[nc.season == NOW].team.nunique()}; "
    f"NCAA {NOW} rows matched to ESPN: {cur.cls.notna().mean():.1%} of players have a class")
weak = votes[(votes.season == NOW) & (votes.n < 6)]
say("team maps with under 6 shared names: " + str([(r.team, NAME.get(r.tid)) for r in weak.itertuples()]))
for y in sorted(portal.cycle.unique()):
    x = portal[portal.cycle == y]
    xo = portal_out[portal_out.cycle == y]
    say(f"portal {y}: {len(x)} entries, {x.aid.notna().mean():.1%} matched to an ESPN athlete id, {xo.player_id.notna().mean():.1%} to a current player")
say("10 random portal matches (entry name -> player name, origin -> dest, player's team now):")
byid = players.set_index("id")
tn = teams.set_index("id").name
for r in portal_out[(portal_out.cycle == NOW - 1) & portal_out.player_id.notna()].sample(10, random_state=7).itertuples():
    pl = byid.loc[r.player_id]
    say(f"  {r.name} -> {pl['name']}; {r.origin_name} -> {r.dest_name}; now {tn[pl.team_id]}")
m = portal_out[portal_out.player_id.notna()]
say(f"share of matched entries whose names agree: {np.mean([norm(a) == norm(byid.loc[p, 'name']) for a, p in zip(m.name, m.player_id)]):.1%}")
say(f"newest dates: stats {AS_STATS}, rosters {AS_ROSTER}, ncaa {AS_NCAA}, cbbd {AS_CBBD}, newest portal entry {portal.entered.dropna().max()}")
say("needs: short means at least " + str(N_USED))
for r in backtest:
    say(f"backtest {r['pos']}: model {r['hits']}/{r['teams_named']}, rule {r['rule_hits']}/{r['rule_named']}, base {r['base_rate']}")
say("ten most-started current players at high majors:")
for r in players[players._level == "High major"].sort_values(["gs", "stat_value"], ascending=False).head(10).itertuples():
    say(f"  {r.name}, {tn[r.team_id]}, {r.pos} {r.cls}, {r.height} in, {r.weight} lb, {r.home_city} {r.home_state}, {r.gp}/{r.gs}, {r.stat_value} ppg, {r.status}, moves {r.moves}, clock {r.clock_left}")
say("the same ten as the raw sources have them (ESPN statistics: points, games, starts; NCAA roster: class, inches, home town):")
for r in players[players._level == "High major"].sort_values(["gs", "stat_value"], ascending=False).head(10).itertuples():
    a, t = int(r.id[3:]), int(r.team_id[3:])
    e = st[(st.season == NOW) & (st.aid == a) & (st.tid == t)].iloc[0]
    x = nc[(nc.season == NOW) & (nc.tid == t) & (nc.k == norm(r.name))]
    other = f"{x.iloc[0].cls} {x.iloc[0].ht} {x.iloc[0].hometown}" if len(x) else "no NCAA row under this name"
    say(f"  {r.name}: {e.pts:.1f}, {e.gp:.0f}, {e.gs:.0f} | {other}")
(OUT / "CHECK.txt").write_text("\n".join(lines) + "\n")
print("\n".join(lines))
