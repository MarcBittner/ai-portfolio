from functools import lru_cache

import numpy as np

from . import data, ranker, retention

TEST_WEEK = data.WEEKS - 1


class Service:
    def __init__(self):
        self.world = data.build()
        self.ranker = ranker.Ranker(self.world, range(2, TEST_WEEK - 1))
        self.menu = self.world.menus[TEST_WEEK]
        self.past = self.world.picks[:, :TEST_WEEK]
        self.personal = self.ranker.score(self.past, self.menu)
        self.popular = self.ranker.popularity(self.past, self.menu)

    def _row(self, i: int, reason: str | None = None) -> dict:
        d = self.world.dishes[self.menu[i]]
        return {"id": d["id"], "name": d["name"], "cuisine": d["cuisine"], "protein": d["protein"], "tags": d["tags"], "why": reason}

    def subscriber(self, sid: int, per_cuisine: int) -> dict:
        past = self.past[sid : sid + 1]
        order = [int(i) for i in np.argsort(-self.personal[sid], kind="stable")]
        top = ranker.diversify(order, self.menu, self.world, per_cuisine)[:8]
        truth = set(self.world.picks[sid, TEST_WEEK].tolist())
        recent = [self.world.dishes[i]["name"] for i in self.past[sid, -1]]
        popular = [int(i) for i in np.argsort(-self.popular[sid], kind="stable")[:8]]
        return {"subscriber": sid, "weeks_subscribed": int(self.world.tenure[sid]), "last_week": recent,
                "personal": [self._row(i, self.ranker.explain(past, self.menu, i)) | {"ordered": int(self.menu[i]) in truth} for i in top],
                "popular": [self._row(i) | {"ordered": int(self.menu[i]) in truth} for i in popular]}

    def cold_start(self, liked: list[int], per_cuisine: int) -> dict:
        past = np.array(liked, dtype=int).reshape(1, 1, -1)
        order = [int(i) for i in np.argsort(-self.ranker.score(past, self.menu)[0], kind="stable") if int(self.menu[i]) not in liked]
        top = ranker.diversify(order, self.menu, self.world, per_cuisine)[:8]
        return {"ranked": [self._row(i, self.ranker.explain(past, self.menu, i).replace("you often order", "you liked").replace("you often pick", "you liked")) for i in top]}

    def starter_dishes(self) -> list[dict]:
        ids = [i for i in range(data.N_DISHES) if i not in set(self.menu.tolist())]
        picked, seen = [], set()
        for i in sorted(ids, key=lambda i: -self.world.dishes[i]["appeal"]):
            d = self.world.dishes[i]
            if (d["cuisine"], d["protein"]) not in seen and len(picked) < 12:
                seen.add((d["cuisine"], d["protein"]))
                picked.append({"id": i, "name": d["name"]})
        return picked

    @lru_cache(maxsize=1)  # noqa: B019
    def evaluation(self) -> dict:
        truth = self.world.picks[:, TEST_WEEK]
        rnd = np.random.default_rng(1).random(self.personal.shape)
        rows = [{"ranker": name, **ranker.ranking_metrics(s, self.menu, truth)} for name, s in
                [("Random order", rnd), ("Most popular first", self.popular), ("Personalized model", self.personal)]]
        weights = [{"feature": f, "weight": float(w)} for f, w in zip(ranker.FEATURES, self.ranker.model.coef_[0], strict=True)]
        retained, _ = retention.outcomes(self.world, self.personal, TEST_WEEK, np.random.default_rng(3))
        hits = (self.menu[None, :, None] == truth[:, None, :]).any(2)
        top = np.argsort(-self.personal, axis=1, kind="stable")[:, :8]
        fit = np.take_along_axis(hits, top, 1).mean(1)
        return {"trained_on_weeks": "3 to 6", "tested_on_week": TEST_WEEK + 1, "subscribers": data.N_SUBS, "menu_size": data.MENU_SIZE,
                "rows": rows, "weights": weights, "drivers": retention.churn_drivers(self.world, fit, retained)}

    def experiment(self, per_arm: int, seed: int) -> dict:
        return retention.experiment(self.world, self.popular, self.personal, TEST_WEEK, per_arm, seed)


@lru_cache(maxsize=1)
def get() -> Service:
    return Service()
