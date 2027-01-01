import json
from pathlib import Path

import jsonschema
import yaml

from labgate import files

SCHEMA = json.loads((Path(__file__).parent / "schemas" / "odcs-3.1.0.schema.json").read_text())


def test_every_contract_passes_the_published_schema():
    paths = sorted((files.ROOT / "contracts").glob("*.odcs.yaml"))
    assert len(paths) == 6
    for path in paths:
        jsonschema.validate(yaml.safe_load(path.read_text()), SCHEMA)


def test_every_product_passes_the_published_schema():
    schema = json.loads((Path(__file__).parent / "schemas" / "odps-1.0.0.schema.json").read_text())
    for path in sorted((files.ROOT / "products").glob("*.odps.yaml")):
        jsonschema.validate(yaml.safe_load(path.read_text()), schema)


def test_every_product_input_is_a_feed_or_another_product():
    products, contracts = files.products(), files.contracts()
    assert len(products) == 8
    for product in products.values():
        assert product.inputs
        assert all(i in products or i in contracts for i in product.inputs)
