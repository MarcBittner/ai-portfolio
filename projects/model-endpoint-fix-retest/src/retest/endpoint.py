"""The only way to the model under test. It answers what the policy allows, counts, and shuts."""
from typing import Literal

import numpy as np
from pydantic import BaseModel, Field

Detail = Literal["full", "2", "1", "label"]


class Policy(BaseModel):
    detail: Detail = "full"
    per_day: int = Field(1000, ge=1, le=1_000_000)
    keys: int = Field(1, ge=1, le=1000)
    days: int = Field(1, ge=1, le=365)

    @property
    def total(self) -> int:
        """Questions one party can ask before somebody notices."""
        return self.per_day * self.keys * self.days


class BudgetSpent(Exception):
    pass


class Endpoint:
    def __init__(self, model, policy: Policy):
        self._model, self._policy, self.used = model, policy, 0

    @property
    def scores(self) -> bool:
        return self._policy.detail != "label"

    @property
    def left(self) -> int:
        return self._policy.total - self.used

    def ask(self, x: np.ndarray) -> np.ndarray:
        """The chance of "yes" for each row, or only 1 and 0 when the policy hides the score."""
        if len(x) > self.left:
            raise BudgetSpent
        self.used += len(x)
        p = self._model.predict_proba(x)[:, 1]
        if self._policy.detail == "label":
            return (p >= .5).astype(float)
        return p if self._policy.detail == "full" else np.round(p, int(self._policy.detail))
