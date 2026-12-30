"""A made-up reading app: books, readers, friends, clubs and what each reader opens next."""
import random
from dataclasses import dataclass, field

GENRES = ["mystery", "romance", "fantasy", "history", "science", "memoir", "horror", "literary"]
FIRST = ["Salt", "Glass", "Winter", "Paper", "Iron", "Hollow", "Amber", "Quiet", "Northern", "Second", "Lantern", "Copper", "Borrowed", "Silver", "Tidal"]
LAST = ["Orchard", "Harbor", "Archive", "Garden", "Signal", "Ledger", "Crossing", "Meridian", "Parlor", "Atlas", "Ferry", "Choir", "Almanac", "Vault", "Station", "Field"]
NAMES = ["Ada", "Bo", "Cleo", "Dev", "Eli", "Fen", "Gia", "Hal", "Ivy", "Jun", "Kai", "Lou", "Mara", "Nils", "Oda", "Pia", "Rex", "Sol", "Tam", "Uma"]


@dataclass
class Reader:
    id: int
    name: str
    segment: str
    past: list[int] = field(default_factory=list)
    today: list[int] = field(default_factory=list)
    next: set[int] = field(default_factory=set)
    likes: tuple = ()
    mood: int = 0
    friends: list[int] = field(default_factory=list)
    club: int = 0


@dataclass
class World:
    books: list
    readers: list
    club_reads: dict


def _draw(rng, weights, k, seen):
    got, w = [], list(weights)
    for i in seen:
        w[i] = 0.0
    for _ in range(k):
        i = rng.choices(range(len(w)), weights=w)[0]
        got.append(i)
        w[i] = 0.0
    return got


def build(seed=7, n_books=240, n_readers=600) -> World:
    rng = random.Random(seed)
    titles = [f"The {a} {b}" for a in FIRST for b in LAST]
    rng.shuffle(titles)
    books = [{"id": i, "title": titles[i], "genre": i % len(GENRES), "pop": rng.paretovariate(1.6)} for i in range(n_books)]
    clubs = 24
    club_genre = [rng.randrange(len(GENRES)) for _ in range(clubs)]
    club_reads = {c: set(rng.sample([b["id"] for b in books if b["genre"] == club_genre[c]], 5)) for c in range(clubs)}

    readers = []
    for i in range(n_readers):
        segment = rng.choices(["active", "lapsed", "new"], weights=[6, 2, 2])[0]
        club = rng.randrange(clubs)
        likes = (club_genre[club], rng.randrange(len(GENRES)))
        readers.append(Reader(i, f"{NAMES[i % len(NAMES)]} #{i}", segment, likes=likes, mood=rng.randrange(len(GENRES)), club=club))
    for r in readers:
        same = [o.id for o in readers if o.club == r.club and o.id != r.id]
        r.friends = rng.sample(same, min(4, len(same)))

    def weights(r, mood_boost):
        out = []
        for b in books:
            w = b["pop"] * 0.5
            if b["genre"] in r.likes:
                w *= 6
            if b["genre"] == r.mood:
                w *= mood_boost
            out.append(w)
        return out

    for r in readers:
        count = {"active": 14, "lapsed": 8, "new": 0}[r.segment]
        r.past = _draw(rng, weights(r, 1), count, []) if count else []
    for r in readers:
        r.today = _draw(rng, weights(r, 14), {"active": 3, "lapsed": 2, "new": 2}[r.segment], r.past)
    for r in readers:
        w = weights(r, 9)
        for f in r.friends:
            for b in readers[f].past + readers[f].today:
                w[b] *= 2.2
        for b in club_reads[r.club]:
            w[b] *= 4
        r.next = set(_draw(rng, w, 5, r.past + r.today))
    return World(books, readers, club_reads)
