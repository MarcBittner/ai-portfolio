"""Search one city's pieces. No query here names a city: the database's row rule does that."""

from . import embed

CANDIDATES = 10
TOP = 3
_COLUMNS = "id, section, title, body, amended"


def _by_meaning(conn, version: int, question: str) -> list[dict]:
    return conn.execute(
        f"SELECT {_COLUMNS} FROM chunks WHERE version = %s AND NOT superseded "
        "ORDER BY embedding <=> %s::vector, id LIMIT %s",
        (version, embed.vector(question), CANDIDATES),
    ).fetchall()


def _by_words(conn, version: int, question: str) -> list[dict]:
    # Any word may match, so the AND that plainto_tsquery builds is turned into OR.
    return conn.execute(
        f"WITH q AS (SELECT replace(plainto_tsquery('english', %s)::text, '&', '|')::tsquery AS q) "
        f"SELECT {_COLUMNS} FROM chunks, q WHERE version = %s AND NOT superseded AND tsv @@ q.q "
        "ORDER BY ts_rank_cd(tsv, q.q) DESC, id LIMIT %s",
        (question, version, CANDIDATES),
    ).fetchall()


def _merge(*rankings: list[dict]) -> list[dict]:
    """Reciprocal rank fusion."""
    scores: dict[int, float] = {}
    rows: dict[int, dict] = {}
    for ranking in rankings:
        for place, row in enumerate(ranking, start=1):
            rows[row["id"]] = row
            scores[row["id"]] = scores.get(row["id"], 0.0) + 1 / (60 + place)
    return [rows[i] for i in sorted(scores, key=lambda i: (-scores[i], i))]


def search(conn, version: int, question: str, how: str, rerank: bool) -> list[dict]:
    if how == "meaning":
        found = _by_meaning(conn, version, question)
    elif how == "words":
        found = _by_words(conn, version, question)
    else:
        found = _merge(_by_words(conn, version, question), _by_meaning(conn, version, question))
    found = found[:CANDIDATES]
    if rerank:
        found = sorted(found, key=lambda r: -embed.word_by_word_score(question, r["body"]))
    return found[:TOP]
