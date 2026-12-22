from decimal import Decimal

from ..checks import equal
from ..fields import find, money

SOCIAL_SECURITY = Decimal("0.062")
MEDICARE = Decimal("0.0145")


def parse(lines: list[str]):
    fields = {
        "tax_year": find(lines, "tax year"),
        "employer": find(lines, "employer(?: name)?"),
        "employee": find(lines, "employee(?: name)?"),
        "wages_box_1": money(lines, "(?:box )?1 wages, tips, other compensation"),
        "federal_tax_box_2": money(lines, "(?:box )?2 federal income tax withheld"),
        "ss_wages_box_3": money(lines, "(?:box )?3 social security wages"),
        "ss_tax_box_4": money(lines, "(?:box )?4 social security tax withheld"),
        "medicare_wages_box_5": money(lines, "(?:box )?5 medicare wages and tips"),
        "medicare_tax_box_6": money(lines, "(?:box )?6 medicare tax withheld"),
    }
    checks = [
        rate_check("box 4 is 6.2% of box 3", fields, "ss_wages_box_3", SOCIAL_SECURITY, "ss_tax_box_4"),
        rate_check(
            "box 6 is 1.45% of box 5", fields, "medicare_wages_box_5", MEDICARE, "medicare_tax_box_6"
        ),
    ]
    return fields, [], checks


def rate_check(name: str, fields: dict, wages: str, rate: Decimal, withheld: str):
    base = fields[wages].value
    expected = None if base is None else (base * rate).quantize(Decimal("0.01"))
    return equal(name, expected, fields[withheld].value, tolerance=Decimal("0.02"))
