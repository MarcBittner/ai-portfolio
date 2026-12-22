import threading

import numpy as np

from . import features, models, optimize, simulate, world

TOP_K = 12


class Desk:
    def __init__(self):
        self.lock = threading.RLock()
        self.db, self.therapists, self.queue = world.build()
        self.by_id = {t["id"]: t for t in self.therapists}
        X, y, held, sessions, self.rates = features.training_frame(self.db, self.therapists)
        self.frame = (X, y, held, sessions)
        self.typical = np.median(X[~held], axis=0)
        self.warm = models.Registry(*self.frame)
        for key in models.CANDIDATES:
            self.warm._train(key)
        self.reset()

    def reset(self):
        with self.lock:
            self.registry = models.Registry(*self.frame)
            self.registry.cache.update(self.warm.cache)
            self.registry.submit("logistic")

    def vec(self, m, t):
        return features.vector(m, self.by_id[t], self.rates.get(t, 0.5))

    def ranked(self, member):
        ids = features.retrieve(self.db, member)
        if not ids:
            return []
        scores = self.registry.predict([self.vec(member, t) for t in ids])
        return sorted(zip(ids, map(float, scores), strict=True), key=lambda p: -p[1])

    def plan(self, slot_factor=1.0):
        with self.lock:
            slots = {t["id"]: round(t["open_slots"] * slot_factor) for t in self.therapists}
            ranked = {m["id"]: self.ranked(m) for m in self.queue}
            options = {m: [p for p in r if slots[p[0]] > 0][:TOP_K] for m, r in ranked.items()}
            out = {}
            for key, fn in (("first_come", optimize.first_come), ("optimized", optimize.integer_program)):
                chosen = fn(self.queue, options, slots)
                got = [dict(options[m])[t] for m, t in chosen.items()]
                out[key] = {"chosen": chosen, "seen": len(chosen), "expected_keep": round(sum(got), 1)}
            rows = []
            for m in sorted(self.queue, key=lambda m: -m["waiting_days"]):
                t = out["optimized"]["chosen"].get(m["id"])
                before = out["first_come"]["chosen"].get(m["id"])
                rows.append({**m, "eligible": len(ranked[m["id"]]), "therapist": self.by_id[t]["name"] if t is not None else None,
                             "score": round(dict(ranked[m["id"]])[t], 2) if t is not None else None,
                             "first_come": self.by_id[before]["name"] if before is not None else None})
            return {"members": rows, "open_slots": sum(slots.values()), "model": self.registry.versions[self.registry.live]["name"],
                    **{k: {"seen": v["seen"], "expected_keep": v["expected_keep"]} for k, v in out.items()}}

    def explain(self, member_id):
        with self.lock:
            member = next((m for m in self.queue if m["id"] == member_id), None)
            if member is None:
                return None
            top = self.ranked(member)[:5]
            cards = []
            for t, score in top:
                x = np.array(self.vec(member, t))
                swapped = []
                for i in range(len(x)):
                    alt = x.copy()
                    alt[i] = self.typical[i]
                    swapped.append(alt)
                delta = score - self.registry.predict(swapped)
                why = sorted(((features.LABELS[features.FEATURES[i]], round(float(d), 2)) for i, d in enumerate(delta) if abs(d) >= 0.02),
                             key=lambda p: -abs(p[1]))[:4]
                th = self.by_id[t]
                cards.append({"name": th["name"], "score": round(score, 2), "years": th["years"], "open_slots": th["open_slots"],
                              "concerns": th["concern"], "times": th["time"], "why": why})
            return {"member": member, "therapists": len(self.therapists), "eligible": len(features.retrieve(self.db, member)),
                    "top": cards, "sql": features.RETRIEVE.strip()}

    def simulate(self, slot_factor=1.0):
        with self.lock:
            rules = self.warm.cache["rules"][0]
            return simulate.run(self.db, self.therapists, self.rates, self.registry.predict,
                                lambda rows: rules.predict_proba(np.array(rows))[:, 1], slot_factor)

    def registry_view(self):
        with self.lock:
            return {"live": self.registry.versions[self.registry.live]["version"], "versions": self.registry.versions,
                    "candidates": [{"key": k, "name": v[0]} for k, v in models.CANDIDATES.items() if k != "rules"]}

    def submit(self, key):
        with self.lock:
            return self.registry.submit(key)
