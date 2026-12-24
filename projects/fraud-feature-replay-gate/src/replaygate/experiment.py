"""The experiment on the sample log: train with and without the feature, then score the test weeks both ways."""

import os
import threading
from collections import OrderedDict

os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np  # noqa: E402
from sklearn.ensemble import HistGradientBoostingClassifier  # noqa: E402

from . import evaluate, sample  # noqa: E402
from .replay import FeatureError, Warehouse, differs  # noqa: E402

LIVE_FEATURES = ("amount", "account_age_days", "ip_ship_km", "express", "avs_match")
TRAIN_DAYS, LABEL_WAIT, TEST_DAYS = 210, 90, 56
WINDOWS = {"settled": 300, "newest": sample.DAYS - TEST_DAYS}
APPROVE = (0.94, 0.95, 0.96, 0.97, 0.98)

_COUNT = """SELECT o.order_id, count(c.order_id) AS value
FROM orders o
LEFT JOIN chargebacks c
  ON c.ship_address_id = o.ship_address_id
{rule}
GROUP BY o.order_id"""
PRESETS = [
    {"id": "submitted", "label": "As submitted",
     "note": "Counts chargebacks at the delivery address, without the order's own.",
     "sql": _COUNT.format(rule="  AND c.order_id <> o.order_id")},
    {"id": "dispute", "label": "Fix 1: dispute date",
     "note": "Counts chargebacks at the delivery address disputed before the day of the order.",
     "sql": _COUNT.format(rule="  AND c.disputed_at < o.cutoff_at")},
    {"id": "load", "label": "Fix 2: load date",
     "note": "Counts chargebacks at the delivery address loaded before the day of the order.",
     "sql": _COUNT.format(rule="  AND c.loaded_at < o.cutoff_at")},
    {"id": "device", "label": "Another idea: device history", "note": "Counts earlier orders from the same device.",
     "sql": """SELECT o.order_id, count(h.order_id) AS value
FROM orders o
LEFT JOIN order_history h
  ON h.device_id = o.device_id
  AND h.loaded_at < o.cutoff_at
GROUP BY o.order_id"""},
]


def day_text(day):
    d = (sample.START + int(day) * sample.DAY).astype("datetime64[D]").item()
    return f"{d.day} {d:%b %Y}"


def money(x):
    return f"-${-x:,.0f}" if round(x) < 0 else f"${x:,.0f}"


class Experiment:
    def __init__(self):
        s = sample.generate()
        self.wh = Warehouse(s.orders, s.chargebacks)
        self.live = s.live
        o = s.orders
        self.day = (o["ordered_at"] - sample.START) // sample.DAY
        self.amount, self.address = o["amount"], o["ship_address_id"]
        self.x = np.column_stack([o[f] for f in LIVE_FEATURES]).astype("float32")
        self.weight = evaluate.weights(s.live, sample.HOLDOUT_RATE)
        self.fraud = np.isin(o["order_id"], s.chargebacks["order_id"])
        self.loaded_day = np.full(len(self.day), np.inf)
        at = np.searchsorted(o["order_id"], s.chargebacks["order_id"])
        self.loaded_day[at] = (s.chargebacks["loaded_at"] - sample.START) / sample.DAY
        settled = self.fraud & (self.day < sample.DAYS - 150)
        self.lags = (self.loaded_day - self.day)[settled]
        self.lock = threading.Lock()
        self.base = {}
        self.cache = OrderedDict()

    def rows(self, window):
        start = WINDOWS[window]
        edges = [start - LABEL_WAIT - TRAIN_DAYS, start - LABEL_WAIT, start, start + TEST_DAYS]
        lo, a, b, hi = (int(i) for i in np.searchsorted(self.day, edges))
        return slice(lo, a), slice(b, hi)

    def _fit(self, window, x):
        """Labels are what had loaded when the test weeks began, as at a real training date."""
        train, _ = self.rows(window)
        use = self.weight[train] > 0
        model = HistGradientBoostingClassifier(max_iter=80, max_leaf_nodes=15, min_samples_leaf=40,
                                               l2_regularization=1.0, early_stopping=False, random_state=0)
        return model.fit(x[train][use], self.loaded_day[train][use] < WINDOWS[window],
                         sample_weight=self.weight[train][use])

    def scores(self, sql, window, replay, progress=lambda done, of: None):
        """Scores of the test weeks: live features only, new feature from the backfill, new feature as replayed."""
        train, test = self.rows(window)
        if window not in self.base:
            self.base[window] = self._fit(window, self.x).predict_proba(self.x[test])[:, 1]
        key = (sql.strip(), window)
        got = self.cache.get(key)
        if got is None:
            back = self.wh.backfill(sql)
            if np.isnan(back[train]).all():
                raise FeatureError("The query returns no value for the training orders, so there is nothing to learn.")
            model = self._fit(window, np.column_stack([self.x, back.astype("float32")]))
            claim = model.predict_proba(np.column_stack([self.x[test], back[test].astype("float32")]))[:, 1]
            got = {"back": back[test], "claim": claim, "model": model, "train_back": back[train]}
        if replay and "now" not in got:
            asked = [(train.start, train.stop), (test.start, test.stop)]
            total = TRAIN_DAYS + TEST_DAYS
            before = self.wh.replay(sql, *asked[0], lambda d, of: progress(d, total))
            now = self.wh.replay(sql, *asked[1], lambda d, of: progress(TRAIN_DAYS + d, total))
            real = got["model"].predict_proba(np.column_stack([self.x[test], now.astype("float32")]))[:, 1]
            got |= {"now": now, "real": real, "train_changed": int(differs(got["train_back"], before).sum())}
            del got["model"], got["train_back"]
        self.cache[key] = got
        self.cache.move_to_end(key)
        while len(self.cache) > 24:
            self.cache.popitem(last=False)
        return self.base[window], got

    def run(self, sql, window, share, replay, progress=lambda done, of: None):
        if not self.lock.acquire(blocking=False):
            progress(0, 0)
            self.lock.acquire()
        try:
            base, got = self.scores(sql, window, replay, progress)
            got = dict(got)
        finally:
            self.lock.release()
        train, test = self.rows(window)
        amount, fraud, weight = self.amount[test], self.fraud[test], self.weight[test]

        def rows(score):
            return evaluate.loss_rows(evaluate.approve(score, share), amount, fraud, weight)

        live, claim = rows(base), rows(got["claim"])
        loaded = evaluate.loaded_share(self.lags, sample.DAYS - self.day[test])
        # Savings are the difference of the rounded losses, so a reader who subtracts them gets the same dollar.
        out = {
            "loss_live": live.sum(), "loss_claim": claim.sum(), "saved_claim": round(live.sum()) - round(claim.sum()),
            "loaded": loaded, "orders": len(amount), "fraud": int(fraud.sum()),
            "declined": len(amount) - int(round(share * len(amount))),
            "holdout": int((self.live[test] == "holdout").sum()),
        }
        if not replay:
            return out
        real = rows(got["real"])
        low, high = evaluate.interval(live - real, self.address[test])
        changed = differs(got["back"], got["now"])
        n_changed = int(changed.sum()) + got["train_changed"]
        out |= {
            "loss_real": real.sum(), "saved_real": round(live.sum()) - round(real.sum()), "low": low, "high": high,
            "changed": n_changed, "replayed": train.stop - train.start + len(amount),
            "changed_test": int(changed.sum()), "changed_fraud": int((changed & fraud).sum()),
            "changed_good": int((changed & ~fraud).sum()),
        }
        out["code"] = evaluate.verdict(n_changed, loaded, low, high)
        out |= explain(out)
        out["examples"] = self._examples(test, got, changed, share)
        return out

    def _examples(self, test, got, changed, share):
        """Changed orders, those that cost money first: declined on the backfill, approved at checkout."""
        said = evaluate.approve(got["claim"], share)
        does = evaluate.approve(got["real"], share)
        cost = evaluate.loss_rows(does & ~said, self.amount[test], self.fraud[test], self.weight[test] > 0)
        order = np.lexsort((-self.amount[test], -cost))
        o, out = self.wh.orders, []
        for j in order[changed[order]][:6]:
            i = test.start + j
            out.append({
                "order_id": int(o["order_id"][i]), "ordered": str(o["ordered_at"][i])[:16].replace("T", " "),
                "cutoff": int(self.day[i]), "amount": float(self.amount[i]),
                "outcome": "fraud" if self.fraud[i] else "unknown" if self.live[i] == "declined" else "no chargeback",
                "backfill": number(got["back"][j]), "checkout": number(got["now"][j]),
                "said": "approve" if said[j] else "decline", "does": "approve" if does[j] else "decline",
                "related": self._related(i),
            })
        return out

    def _related(self, i):
        """Chargebacks that share the address, device or buyer, latest loaded first."""
        c, o = self.wh.chargebacks, self.wh.orders
        by = {"address": "ship_address_id", "device": "device_id", "buyer": "buyer_id"}
        hit = {name: c[col] == o[col][i] for name, col in by.items()}
        at = np.flatnonzero(np.logical_or.reduce(list(hit.values())))
        at = at[np.argsort(-c["loaded_at"][at].astype("int64"))]
        opened = (c["disputed_at"] - sample.START) / sample.DAY
        loaded = (c["loaded_at"] - sample.START) / sample.DAY
        late = [k for k in at if loaded[k] >= self.day[i]]
        # The latest rows are the least telling; keep the ones closest to the checkout on either side.
        keep = late[-4:] + [k for k in at if loaded[k] < self.day[i]][:2]
        return {
            "late": len(late), "loaded": len(at) - len(late),
            "own": bool((c["order_id"][at] == o["order_id"][i]).any()),
            "rows": [{"order_id": int(c["order_id"][k]), "own": bool(c["order_id"][k] == o["order_id"][i]),
                      "shares": [name for name in by if hit[name][k]], "disputed": round(float(opened[k]), 2),
                      "loaded": round(float(loaded[k]), 2)} for k in keep],
        }


def number(x):
    return None if np.isnan(x) else round(float(x), 4)


def explain(r):
    """The verdict in words. Every figure in it comes from the same result."""
    span = f"{money(r['low'])} to {money(r['high'])}"
    if r["code"] in ("block", "fix"):
        who = f"{r['changed']:,} of {r['replayed']:,} orders get another value at checkout than in the backfill"
        if r["fraud"] and r["changed_fraud"] / r["fraud"] > 2 * r["changed_test"] / r["orders"]:
            who += f". In the test weeks it hits {r['changed_fraud']} of {r['fraud']} fraud orders"
        promise = (f"The backfill promises {money(r['saved_claim'])} less loss. Shipped as it is, "
                   f"the same model would save {money(r['saved_real'])} (95% range {span}).")
        if r["code"] == "block":
            promise += " That range includes no gain at all."
        return {"title": "Do not ship: the feature reads the future", "reason": f"{who}. {promise}",
                "next": "From every table except orders, read only rows with loaded_at < o.cutoff_at."}
    if r["code"] == "wait":
        return {"title": "Too early to judge",
                "reason": f"The feature is clean, but only {r['loaded']:.0%} of the chargebacks to expect for these "
                          "weeks have loaded. Fraud that is still on its way counts as a good order here.",
                "next": "Judge it on the settled weeks, or wait."}
    clean = f"All {r['replayed']:,} orders get the same value both ways. "
    if r["code"] == "ready":
        return {"title": "Ready for a shadow run",
                "reason": f"{clean}At the same approval rate it cuts loss by {money(r['saved_real'])} "
                          f"(95% range {span}).",
                "next": "Run it beside the live model without letting it decide, and compare the logged feature "
                        "values with this replay."}
    if r["code"] == "worse":
        return {"title": "Clean, but worse than live",
                "reason": f"{clean}At the same approval rate it adds {money(-r['saved_real'])} of loss "
                          f"(95% range of the saving {span}).",
                "next": "Drop it, or find out why the training weeks do not carry over to the test weeks."}
    return {"title": "Clean, but not proven",
            "reason": f"{clean}The saving is {money(r['saved_real'])}, but the 95% range runs from {span} "
                      "and includes zero.",
            "next": "Do not ship on this evidence. A longer test or a larger holdout narrows the range."}
