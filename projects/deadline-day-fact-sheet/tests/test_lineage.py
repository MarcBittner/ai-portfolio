import json
from pathlib import Path

import jsonschema

from factsheet import lineage

SCHEMA = Path(__file__).parent / "schema"


def load(name):
    return json.loads((SCHEMA / name).read_text())


def test_run_record_fits_the_published_schema(store):
    for reader in ("scout", "coach", "doctor"):
        event = lineage.run_record(store, reader)
        core = load("OpenLineage.json")
        jsonschema.validate(event, {"$ref": "#/$defs/RunEvent", "$defs": core["$defs"]})
        facet = load("ColumnLineageDatasetFacet.json")
        defs = {**facet.get("$defs", {})}
        for out in event["outputs"]:
            body = {"columnLineage": out["facets"]["columnLineage"]}
            schema = json.loads(json.dumps(facet).replace("https://openlineage.io/spec/2-0-2/OpenLineage.json", "urn:ol"))
            schema["$defs"] = {**defs, "ol": core}
            schema = json.loads(json.dumps(schema).replace("urn:ol#/$defs/", "#/$defs/ol/$defs/"))
            jsonschema.validate(body, schema)


def test_columns_that_only_steer_the_choice_are_indirect(store):
    event = lineage.run_record(store, "scout")
    (minutes,) = [o for o in event["outputs"] if o["name"] == "sheet.minutes"]
    kinds = {f["field"]: f["transformations"][0]["type"]
             for f in minutes["facets"]["columnLineage"]["fields"]["value"]["inputFields"]}
    assert kinds["value"] == "DIRECT" and kinds["question"] == "INDIRECT" and kinds["replaces"] == "INDIRECT"
