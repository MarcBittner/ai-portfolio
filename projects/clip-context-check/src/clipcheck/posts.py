"""Why this clip: inquiries by how a past post opened, counted from the made-up table of posts."""

import json
import sqlite3

from .talks import DATA

NAMES = {"mistake": "a mistake", "gain": "a gain", "number": "a number", "advice": "a piece of advice",
         "story": "a story", "joke": "a joke"}
FEWEST = 5

_db = sqlite3.connect(":memory:", check_same_thread=False)
_db.execute("CREATE TABLE posts (opens_with TEXT, views INTEGER, inquiries INTEGER)")
_db.executemany("INSERT INTO posts VALUES (:opens_with, :views, :inquiries)",
                json.loads((DATA / "posts.json").read_text()))


def _count(kind: str) -> tuple[int, int]:
    query = "SELECT COUNT(*), COALESCE(SUM(inquiries), 0) FROM posts WHERE opens_with = ?"
    return _db.execute(query, (kind,)).fetchone()


def why_line(kind: str) -> str:
    posts, inquiries = _count(kind)
    name = NAMES.get(kind, "something else")
    if posts < FEWEST:
        return f"Posts that open with {name}: too few posts to tell ({posts})."
    other = "mistake" if kind == "gain" else "gain"
    other_posts, other_inquiries = _count(other)
    return (f"Posts that open with {name} brought {inquiries} inquiries from {posts} posts; "
            f"those that open with {NAMES[other]} {other_inquiries} from {other_posts}.")
