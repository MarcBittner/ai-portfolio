"""The active-learning loop: align the teacher, distil the student, pick the next clips to label."""

import hashlib
import time

import numpy as np
import torch
from torch.nn import functional as F

from .corpus import CITIES, CONDITIONS, EVENTS, RARE_IDS, make
from .models import LoRAHead, Student, Teacher, params
from .pretrain import WEIGHTS, pretrain

SEED_COMMON, SEED_PER_RARE, PER_ROUND, MAX_ROUNDS = 140, 2, 60, 4
STRATEGIES = ("targeted", "random")


class Loop:
    def __init__(self):
        torch.set_num_threads(1)
        if not WEIGHTS.exists():
            pretrain()
        self.teacher = Teacher()
        self.teacher.load_state_dict(torch.load(WEIGHTS, weights_only=True))
        self.teacher.eval().requires_grad_(False)
        self.fleet = make(8000, seed=202)
        self.held = make(6000, seed=303)
        self.x = torch.from_numpy(self.fleet.x)
        self.held_x = torch.from_numpy(self.held.x)
        with torch.no_grad():
            # Encoded in blocks to keep peak memory inside a small container.
            self.enc = torch.cat([self.teacher.encode(b) for b in self.x.split(500)])
            self.held_enc = torch.cat([self.teacher.encode(b) for b in self.held_x.split(500)])
        rng = np.random.default_rng(5)
        common = rng.choice(np.flatnonzero(~np.isin(self.fleet.y, RARE_IDS)), SEED_COMMON, replace=False)
        rare = [rng.choice(np.flatnonzero(self.fleet.y == k), SEED_PER_RARE, replace=False) for k in RARE_IDS]
        self.seed = np.concatenate([common, *rare]).tolist()
        self.reset()

    def reset(self):
        self.labelled = list(self.seed)
        self.history = []
        self._train()
        self._record("start", [])

    def _train(self):
        torch.manual_seed(11)
        y = torch.from_numpy(self.fleet.y)
        ids = torch.tensor(self.labelled)
        counts = torch.bincount(y[ids], minlength=len(EVENTS)).float().clamp(min=1)
        weight = counts.sum().sqrt() / counts.sqrt()
        self.lora = LoRAHead(self.teacher)
        opt = torch.optim.AdamW(self.lora.parameters(), lr=4e-3, weight_decay=0.02)
        for _ in range(60):
            batch = ids[torch.randint(0, len(ids), (96,))]
            loss = F.cross_entropy(self.lora(self.teacher, self.enc[batch]), y[batch], weight=weight)
            opt.zero_grad()
            loss.backward()
            opt.step()

        with torch.no_grad():
            self.teacher_p = self._teacher_probs(self.enc)
        # Rare-looking clips are oversampled so the student sees enough of them to copy the teacher.
        rare_like = self.teacher_p[:, RARE_IDS].max(1).values.topk(600).indices
        pool = torch.cat([rare_like, torch.randperm(len(self.x))[:2400]])
        self.student = Student()
        opt = torch.optim.AdamW(self.student.parameters(), lr=8e-3, weight_decay=0.01)
        for _ in range(250):
            batch = pool[torch.randint(0, len(pool), (192,))]
            seen = ids[torch.randint(0, len(ids), (64,))]
            distill = F.kl_div(
                self.student(self.x[batch]).log_softmax(1), self.teacher_p[batch], reduction="batchmean"
            )
            hard = F.cross_entropy(self.student(self.x[seen]), y[seen], weight=weight)
            loss = distill + 0.5 * hard
            opt.zero_grad()
            loss.backward()
            opt.step()
        with torch.no_grad():
            self.student_p = self.student(self.x).softmax(1)

    def _teacher_probs(self, encoded):
        return torch.cat([self.lora(self.teacher, b) for b in encoded.split(1000)]).softmax(1)

    def _found(self, probs: np.ndarray, event: int, mask: np.ndarray) -> tuple[int, int]:
        """True events among the top N clips, where N is how many exist in this slice."""
        truth = self.held.y[mask] == event
        n = int(truth.sum())
        top = np.argsort(-probs[mask, event], kind="stable")[:n]
        return int(truth[top].sum()), n

    def _recall(self, probs: np.ndarray, mask: np.ndarray) -> float:
        hits = [self._found(probs, k, mask) for k in RARE_IDS]
        return sum(h for h, _ in hits) / max(1, sum(n for _, n in hits))

    def _record(self, strategy: str, added: list[int]):
        with torch.no_grad():
            student = self.student(self.held_x).softmax(1).numpy()
            teacher = self._teacher_probs(self.held_enc).numpy()
        every = np.ones(len(self.held), bool)
        self.history.append(
            {
                "round": len(self.history),
                "strategy": strategy,
                "labelled": len(self.labelled),
                "rare_added": int(np.isin(self.fleet.y[added], RARE_IDS).sum()),
                "added": len(added),
                "student": round(self._recall(student, every), 3),
                "teacher": round(self._recall(teacher, every), 3),
                "events": [
                    {"event": EVENTS[k], "found": f, "exist": n}
                    for k in RARE_IDS
                    for f, n in [self._found(student, k, every)]
                ],
                "conditions": {
                    name: round(self._recall(student, self.held.cond == i), 3) for i, name in enumerate(CONDITIONS)
                },
            }
        )

    def pick(self, strategy: str) -> list[int]:
        free = np.setdiff1d(np.arange(len(self.fleet)), self.labelled)
        if strategy == "random":
            rng = np.random.default_rng(1000 + len(self.history))
            return rng.choice(free, PER_ROUND, replace=False).tolist()
        t, s = self.teacher_p.numpy(), self.student_p.numpy()
        chosen: list[int] = []
        for k in RARE_IDS:
            likely = (t[:, k] + s[:, k]) / 2
            doubt = 0.15 + np.abs(t[:, k] - s[:, k]) + (1 - t.max(1))
            score = np.sqrt(likely) * doubt
            order = free[np.argsort(-score[free], kind="stable")]
            chosen += [int(i) for i in order if i not in chosen][: PER_ROUND // len(RARE_IDS)]
        return chosen

    def step(self, strategy: str) -> list[dict]:
        if strategy not in STRATEGIES:
            raise ValueError("unknown strategy")
        if len(self.history) > MAX_ROUNDS:
            raise ValueError("round limit reached, press Start over")
        added = self.pick(strategy)
        self.labelled += added
        self._train()
        self._record(strategy, added)
        return [self.clip(i) for i in sorted(added, key=lambda i: self.fleet.y[i] not in RARE_IDS)[:8]]

    def clip(self, i: int) -> dict:
        y = int(self.fleet.y[i])
        return {
            "id": "clip-" + hashlib.sha1(str(i).encode()).hexdigest()[:8],
            "event": EVENTS[y],
            "kind": y,
            "condition": CONDITIONS[self.fleet.cond[i]],
            "city": CITIES[self.fleet.city[i]],
        }

    def search(self, event: int, condition: str | None = None) -> dict:
        if event not in RARE_IDS:
            raise ValueError("unknown event")
        keep = np.arange(len(self.fleet))
        if condition:
            keep = keep[self.fleet.cond == CONDITIONS.index(condition)]
        t0 = time.perf_counter()
        with torch.no_grad():
            first = self.student(self.x[keep]).softmax(1)[:, event]
        shortlist = keep[first.topk(min(200, len(keep))).indices.numpy()]
        t1 = time.perf_counter()
        with torch.no_grad():
            second = self.lora(self.teacher, self.teacher.encode(self.x[shortlist])).softmax(1)[:, event]
        t2 = time.perf_counter()
        order = second.argsort(descending=True)[:12].numpy()
        results = []
        for j in order:
            i = int(shortlist[j])
            results.append(
                self.clip(i) | {"score": round(float(second[j]), 3), "match": bool(self.fleet.y[i] == event)}
            )
        return {
            "results": results,
            "scanned": len(keep),
            "reranked": len(shortlist),
            "student_ms": round((t1 - t0) * 1000, 1),
            "teacher_ms": round((t2 - t1) * 1000, 1),
            "exist": int((self.fleet.y[keep] == event).sum()),
        }

    def cost(self) -> dict:
        sample = self.x[:1000]
        with torch.no_grad():
            t0 = time.perf_counter()
            self.student(sample)
            t1 = time.perf_counter()
            for block in sample.split(250):
                self.lora(self.teacher, self.teacher.encode(block))
            t2 = time.perf_counter()
        return {
            "teacher_params": params(self.teacher) - params(self.teacher.pretrain_head) + params(self.lora),
            "adapter_params": params(self.lora),
            "student_params": params(self.student),
            "teacher_ms_per_1000": round((t2 - t1) * 1000, 1),
            "student_ms_per_1000": round((t1 - t0) * 1000, 1),
        }

    def state(self) -> dict:
        return {
            "fleet": len(self.fleet),
            "held_out": len(self.held),
            "events": [{"id": k, "name": EVENTS[k]} for k in RARE_IDS],
            "history": self.history,
            "rounds_left": MAX_ROUNDS + 1 - len(self.history),
            "cost": self.cost(),
        }
