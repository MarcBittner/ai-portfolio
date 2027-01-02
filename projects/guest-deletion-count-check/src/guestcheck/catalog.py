"""What the data catalog knows: the columns marked as personal data in the dbt project."""
from functools import cache

import yaml

from . import warehouse


def _yaml(name):
    return yaml.safe_load((warehouse.DBT / "models" / name).read_text())


@cache
def personal_columns():
    """{"schema.table.column"}; the extract inherits the marks of the model its exposure reads."""
    marked = set()
    for source in _yaml("sources.yml")["sources"]:
        for table in source["tables"]:
            for column in table["columns"]:
                if column.get("meta", {}).get("personal_data"):
                    marked.add(f"{source['name']}.{table['name']}.{column['name']}")
    for model in _yaml("schema.yml")["models"]:
        layer = model["name"].split("_")[0]
        for column in model["columns"]:
            if column.get("meta", {}).get("personal_data"):
                marked.add(f"{layer}.{model['name']}.{column['name']}")
    report = {c.split(".")[-1] for c in marked if c.startswith("gold.gold_guest_sales.")}
    marked |= {f"extract.guest_sales.{c}" for c in warehouse.extract_columns() if c in report}
    return frozenset(marked)


@cache
def definition():
    return next(m["description"] for m in _yaml("schema.yml")["models"] if m["name"] == "gold_tickets_sold")
