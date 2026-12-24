from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction

CENT = Decimal("0.01")


def _refuse(self, *_):
    raise TypeError(f"'{self.code}' stands for no number and cannot be calculated with or compared")


@dataclass(frozen=True)
class NoNumber:
    """Why there is no number. `sent_as` is what a lender's system receives in the field."""

    code: str
    sent_as: int
    reason: str


for _name in ("add", "sub", "mul", "truediv", "floordiv", "mod", "divmod", "pow"):
    setattr(NoNumber, f"__{_name}__", _refuse)
    setattr(NoNumber, f"__r{_name}__", _refuse)
for _name in ("neg", "pos", "abs", "lt", "le", "gt", "ge", "bool", "int", "float", "complex", "index", "round", "trunc", "floor", "ceil"):
    setattr(NoNumber, f"__{_name}__", _refuse)

Value = Decimal | NoNumber


def quotient(top: int, bottom: int) -> Decimal:
    """top / bottom to two decimals, half a cent rounded away from zero."""
    f = Fraction(top, bottom)
    return (Decimal(f.numerator) / Decimal(f.denominator)).quantize(CENT, ROUND_HALF_UP)


def to_json(value: Value) -> dict:
    if isinstance(value, NoNumber):
        return {"kind": "none", "code": value.code, "sent_as": value.sent_as, "reason": value.reason}
    return {"kind": "number", "value": str(value)}
