"""Index, score, and move the pointer only when every city passes."""

import psycopg

from . import answer, cut, db, embed, ground, search, writer

# The one setting every city shares. Releases go through the same gate as a city's file.
SHARED = {"bar": "two"}
SHARED_CHANGE = {"bar": "one"}


def build(conn, space: str, version: int, city, settings: dict) -> None:
    db.scope(conn, space, city.key)
    for section in city.sections:
        for body in cut.cut_section(section["text"], settings["cut"], settings["keep_tables"]):
            conn.execute(
                "INSERT INTO chunks (space, version, city, section, title, body, amended, superseded, embedding) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::vector)",
                (space, version, city.key, section["id"], section["title"], body, section["amended"],
                 section["superseded"], embed.vector(body)),
            )  # fmt: skip


def run_question(
    conn, space: str, version: int, city, settings: dict, shared: dict, question: str, live=False, word=True
) -> dict:
    """One question against one city's index, from search to a checked answer."""
    db.scope(conn, space, city.key)
    lot = answer.lot_in(question)
    lot_district = None
    if lot and city.map and lot in city.map["lots"]:
        lot_district = db.district_of(conn, city.map["lots"][lot])
    asked = answer.expand(question, settings["synonyms"])
    pieces = search.search(conn, version, asked, settings["search"], settings["rerank"])
    evidence = answer.find_evidence(
        question, city, pieces, settings["synonyms"], answer.BARS[shared["bar"]], lot_district
    )
    result = {
        "question": question,
        "refused": "refused" in evidence,
        "found_sections": [p["section"] for p in pieces],
        "pieces": [{"section": p["section"], "title": p["title"], "text": p["body"]} for p in pieces],
        "district_from_map": lot_district,
        "lot": lot if lot_district else None,
        "writer": "rules",
        "section": None,
        "quote": "",
        "note": "",
        "problems": [],
    }
    if result["refused"]:
        result["answer"] = evidence["refused"]
        return result

    piece = evidence["piece"]
    section = next(s for s in city.sections if s["id"] == piece["section"] and not s["superseded"])
    text = writer.prompt(city.name, city.units, question, piece["body"], lot_district)
    written, source = None, "rules"
    if word and live and writer.gateway_configured():
        written, source = writer.ask_gateway(text), "model"
        # A model reply that the check rejects is dropped, and the next writer answers.
        if written and ground.problems(written["answer"], written["quote"], section["text"], city.districts):
            written = None
    if word and not written:
        written, source = writer.recorded(text), "recorded"
    if not written:
        written, source = {"answer": evidence["answer"], "quote": evidence["quote"]}, "rules"
    said_nothing = written["answer"].startswith("This code does not say")
    result.update(
        answer=written["answer"],
        quote=written["quote"],
        writer=source,
        section={"id": section["id"], "title": section["title"], "text": section["text"]},
        problems=[] if said_nothing else ground.problems(
            written["answer"], written["quote"], section["text"], city.districts
        ),
        refused=said_nothing,
    )  # fmt: skip
    if section["amended"]:
        result["note"] = f"Section {section['id']} was amended in {section['amended']}. The older text no longer applies."
    return result


def _why_missed(expected: dict, result: dict, city, settings: dict) -> str:
    if expected.get("refuse"):
        return "It found a sentence to answer from, although this code does not say."
    section = next(s for s in city.sections if s["id"] == expected["section"] and not s["superseded"])
    pieces = cut.cut_section(section["text"], settings["cut"], settings["keep_tables"])
    if cut.table_was_cut(section["text"], pieces):
        return f"The table in section {section['id']} ({section['title']}) was cut apart."
    if expected["section"] not in result["found_sections"]:
        return f"Search did not find section {section['id']} ({section['title']})."
    if result["problems"]:
        return f"The answer failed the check: {result['problems'][0]}."
    return "The right section was found, but no sentence in it matched the question's words."


def score_city(conn, space: str, version: int, city, settings: dict, shared: dict) -> dict:
    totals = {"retrieval": [0, 0], "grounding": [0, 0], "refusal": [0, 0]}
    questions = []
    for expected in city.questions:
        # Refusing is the code's decision, made before any writer is asked, so no wording can hide a miss.
        result = run_question(
            conn, space, version, city, settings, shared, expected["ask"], word=not expected.get("refuse")
        )
        if expected.get("refuse"):
            ok = result["refused"]
            totals["refusal"][0] += ok
            totals["refusal"][1] += 1
        else:
            found = expected["section"] in result["found_sections"]
            grounded = not result["refused"] and not result["problems"]
            right = bool(result["section"]) and result["section"]["id"] == expected["section"]
            ok = found and grounded and right and expected["value"] in result["answer"]
            totals["retrieval"][0] += found
            totals["retrieval"][1] += 1
            totals["grounding"][0] += grounded
            totals["grounding"][1] += 1
        result["passed"] = bool(ok)
        result["why"] = "" if ok else _why_missed(expected, result, city, settings)
        questions.append(result)
    missed = [q for q in questions if not q["passed"]]
    cut_piece = None
    table_miss = next((q for q in missed if "cut apart" in q["why"]), None)
    if table_miss:
        wanted = next(e["section"] for e in city.questions if e["ask"] == table_miss["question"])
        section = next(s for s in city.sections if s["id"] == wanted and not s["superseded"])
        parts = cut.cut_section(section["text"], settings["cut"], settings["keep_tables"])
        cut_piece = {"section": wanted, "parts": parts}
    return {
        "key": city.key,
        "name": city.name,
        "passed": not missed,
        "missed": len(missed),
        "total": len(questions),
        "scores": totals,
        "reason": table_miss["why"] if table_miss else (missed[0]["why"] if missed else ""),
        "cut_piece": cut_piece,
        "questions": questions,
    }


def _attempt(conn, space: str, version: int, cities: list, settings: dict, shared: dict, required: set, keep=True) -> tuple:
    """Build the new index beside the old one and score it. It is kept only if every required city passes."""
    with conn.transaction():
        for city in cities:
            build(conn, space, version, city, settings[city.key])
        scores = {c.key: score_city(conn, space, version, c, settings[c.key], shared) for c in cities}
        passed = all(scores[key]["passed"] for key in required)
        if not (passed and keep):
            raise psycopg.Rollback()
    return passed, scores


def _settings(cities: dict, visit: dict) -> dict:
    return {key: visit["settings"].get(key, city.settings) for key, city in cities.items()}


def first_visit(conn, space: str, cities: dict) -> dict:
    """Version 1 holds the live cities. The waiting ones are scored and left off."""
    live = [c for c in cities.values() if c.live]
    waiting = [c for c in cities.values() if not c.live]
    settings = {key: city.settings for key, city in cities.items()}
    _, scores = _attempt(conn, space, 1, live, settings, SHARED, set())
    for city in waiting:
        _, more = _attempt(conn, space, 2, [city], settings, SHARED, set(), keep=False)
        scores.update(more)
    return {
        "live": {"version": 1, "cities": [c.key for c in live], "shared": SHARED, "settings": settings},
        "history": [],
        "settings": {},
        "scores": scores,
        "next_version": 2,
        "last": None,
    }


def _forget_old_versions(conn, space: str, cities: dict, visit: dict) -> None:
    """Three earlier versions are enough to roll back to."""
    while len(visit["history"]) > 3:
        gone = visit["history"].pop(0)["version"]
        for key in cities:
            db.scope(conn, space, key)
            conn.execute("DELETE FROM chunks WHERE version = %s", (gone,))


def release_city(conn, space: str, cities: dict, visit: dict, key: str, chosen: dict) -> None:
    visit["settings"][key] = chosen
    settings = _settings(cities, visit)
    live = visit["live"]
    members = sorted(set(live["cities"]) | {key}, key=list(cities).index)
    version = visit["next_version"]
    passed, scores = _attempt(
        conn, space, version, [cities[k] for k in members], settings, live["shared"], set(members)
    )
    visit["scores"].update(scores)
    failed = [scores[k]["name"] for k in members if not scores[k]["passed"]]
    if passed:
        visit["history"].append(live)
        visit["live"] = {"version": version, "cities": members, "shared": live["shared"], "settings": settings}
        visit["next_version"] = version + 1
        _forget_old_versions(conn, space, cities, visit)
        visit["last"] = {"action": "release", "ok": True, "city": cities[key].name, "version": version}
    else:
        visit["last"] = {"action": "release", "ok": False, "city": cities[key].name, "failed": failed,
                         "version": live["version"]}  # fmt: skip


def change_shared(conn, space: str, cities: dict, visit: dict) -> None:
    settings = _settings(cities, visit)
    live = visit["live"]
    version = visit["next_version"]
    waiting = [k for k in cities if k not in live["cities"]]
    passed, scores = _attempt(
        conn, space, version, list(cities.values()), settings, SHARED_CHANGE, set(live["cities"])
    )
    effect = [
        {"name": cities[k].name, "waiting": k in waiting, "before": visit["scores"][k]["missed"],
         "after": scores[k]["missed"], "total": scores[k]["total"]}
        for k in cities
    ]  # fmt: skip
    broken = [
        {"name": scores[k]["name"], "question": q["question"], "answer": q["answer"], "why": q["why"]}
        for k in live["cities"]
        for q in scores[k]["questions"]
        if not q["passed"]
    ]
    if passed:
        visit["history"].append(live)
        visit["live"] = {"version": version, "cities": live["cities"], "shared": SHARED_CHANGE,
                         "settings": live["settings"]}  # fmt: skip
        visit["scores"].update(scores)
        visit["next_version"] = version + 1
        _forget_old_versions(conn, space, cities, visit)
    visit["last"] = {"action": "shared", "ok": passed, "effect": effect, "broken": broken,
                     "version": visit["live"]["version"]}  # fmt: skip


def roll_back(conn, space: str, cities: dict, visit: dict) -> None:
    """The pointer goes back. The older index is still there, so nothing is rebuilt."""
    left = visit["live"]
    visit["live"] = visit["history"].pop()
    for key in visit["live"]["cities"]:
        settings = visit["live"]["settings"][key]
        visit["scores"][key] = score_city(
            conn, space, visit["live"]["version"], cities[key], settings, visit["live"]["shared"]
        )
    visit["last"] = {"action": "rollback", "ok": True, "version": visit["live"]["version"],
                     "from_version": left["version"]}  # fmt: skip
