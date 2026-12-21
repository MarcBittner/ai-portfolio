import random

WINDOW = 60
OOO = 10
SELLERS = [f"seller-{i}" for i in range(1, 7)]


def stream(seed: int = 7, n: int = 480, span: int = 300) -> list[dict]:
    r = random.Random(seed)
    evs = []
    for _ in range(n):
        t = max(0.0, round(len(evs) * span / n + r.uniform(-0.5, 0.5), 2))
        delay = r.uniform(25, 45) if r.random() < 0.03 else r.uniform(0, 6)
        evs.append((t + delay, {"key": r.choice(SELLERS), "t": t, "v": r.randint(1, 40)}))
    evs.sort(key=lambda x: x[0])
    return [{**e, "offset": i} for i, (_, e) in enumerate(evs)]
