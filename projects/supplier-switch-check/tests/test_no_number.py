"""A code that stands for "no number" cannot be used as one."""
import operator
from decimal import Decimal
from statistics import mean

import pytest
from helpers import ALL_RULES, DRAFT, imported, job, sample, side

from switchcheck.compare import compare
from switchcheck.values import NoNumber

CODE = NoNumber("not_enough_history", -9997, "180 of 330 days needed")


@pytest.mark.parametrize("op", [operator.add, operator.sub, operator.mul, operator.truediv, operator.floordiv, operator.mod,
                                operator.pow, operator.lt, operator.le, operator.gt, operator.ge])
@pytest.mark.parametrize("other", [1, Decimal("2.50"), CODE])
def test_arithmetic_and_comparison_raise(op, other):
    with pytest.raises(TypeError):
        op(CODE, other)
    with pytest.raises(TypeError):
        op(other, CODE)


@pytest.mark.parametrize("use", [int, float, bool, abs, round, operator.neg, Decimal, lambda c: sum([1, c]), lambda c: mean([1, c]),
                                 lambda c: max(1, c)])
def test_turning_it_into_a_number_raises(use):
    with pytest.raises(TypeError):
        use(CODE)


@pytest.mark.parametrize("rules", [DRAFT, ALL_RULES])
def test_p090_is_blank_not_wrong(tmp_path, rules):
    old, new = sample(tmp_path, "--only", "hand")
    left, right = imported(old, ALL_RULES)["P-090"], imported(new, rules)["P-090"]
    reply = compare(job("P-090", side(left, True), side(right, rules["own_transfers"]), detail=True))
    result = reply["result"]
    assert result["left"]["values"]["average_income"] == {"kind": "number", "value": "3900.00"}
    assert result["left"]["answer"] == "yes"
    blank = result["right"]["values"]["average_income"]
    assert blank["kind"] == "none" and "value" not in blank and blank["reason"] == "180 of 330 days needed"
    assert result["right"]["answer"] == "none"
    assert reply["detail"]["explain"]["average_income"] == {"kind": "vanishes", "shares": [], "causes": ["short_history"]}
    assert "1950.00" not in str(reply)
