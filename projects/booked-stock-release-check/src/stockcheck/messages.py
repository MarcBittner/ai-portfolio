"""The two shop floor message types, by their published names and nesting, and a check of their fields."""

from decimal import Decimal

PICKING = "ProdProductionOrderPickingList"
FINISHED = "ProdProductionOrderReportFinished"

ERROR_CAUSES = ("None", "Material", "Machine", "OperatingStaff")

# name: (type, must)
HEADER = {
    PICKING: {"ProductionOrderNumber": ("String", True), "PickingListLines": ("List", True)},
    FINISHED: {"ProductionOrderNumber": ("String", True), "ReportFinishedLines": ("List", True)},
}
LINES = {
    PICKING: (
        "PickingListLines",
        {
            "ItemNumber": ("String", True),
            "ConsumptionBOMQuantity": ("Real", False),
            "BOMUnitSymbol": ("String", False),
            "ConsumptionDate": ("Date", False),
            "OperationNumber": ("Integer", False),
            "ErrorCause": ("Enum", False),
        },
    ),
    FINISHED: (
        "ReportFinishedLines",
        {
            "ItemNumber": ("String", False),
            "ReportedGoodQuantity": ("Real", False),
            "ReportedErrorQuantity": ("Real", False),
            "ErrorCause": ("Enum", False),
            "ReportAsFinishedDate": ("Date", False),
        },
    ),
}


def _fits(kind, value):
    if kind == "String":
        return isinstance(value, str) and bool(value)
    if kind == "Integer":
        return isinstance(value, int)
    if kind == "Real":
        return isinstance(value, Decimal)
    if kind == "Enum":
        return value in ERROR_CAUSES
    if kind == "Date":
        return isinstance(value, str) and len(value) == 10 and value[4] == "-" and value[7] == "-"
    return isinstance(value, list) and bool(value)


def _check(record, fields, where):
    problems = [f"{where}: {name} is missing" for name, (_, must) in fields.items() if must and name not in record]
    for name, value in record.items():
        if name not in fields:
            problems.append(f"{where}: {name} is not a field of this message")
        elif not _fits(fields[name][0], value):
            problems.append(f"{where}: {name} is not a {fields[name][0]}")
    return problems


def problems(message):
    """What is wrong with a message's fields; empty when it fits the published list."""
    kind, content = message["type"], message["content"]
    list_name, line_fields = LINES[kind]
    found = _check(content, HEADER[kind], kind)
    for line in content.get(list_name, []):
        found += _check(line, line_fields, list_name)
    return found
