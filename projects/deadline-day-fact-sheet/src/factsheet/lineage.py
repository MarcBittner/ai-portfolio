"""One record per run, in the form of an OpenLineage run event with the column lineage facet."""
import hashlib
import uuid

from .sheet import RULES, fact_reads, make_sheet, readable_reports, report_inputs, to_bytes

NS = "deadline-day-fact-sheet"
PRODUCER = "https://github.com/MarcBittner/ai-portfolio"
FACET = "https://openlineage.io/spec/facets/1-2-0/ColumnLineageDatasetFacet.json"
EVENT = "https://openlineage.io/spec/2-0-2/OpenLineage.json#/$defs/RunEvent"
# Columns whose value ends up in the output. Every other column read only steers which row is taken.
CARRIED = {"value", "out_of", "word", "minutes", "note", "released_at", "entered", "as_of", "file", "received"}


def column_lineage(reads):
    fields = [{"namespace": NS, "name": table, "field": column, "transformations": [
        {"type": "DIRECT", "subtype": "IDENTITY"} if column in CARRIED
        else {"type": "INDIRECT", "subtype": "FILTER"}]} for table, column in sorted(reads)]
    return {"_producer": PRODUCER, "_schemaURL": FACET, "fields": {"value": {"inputFields": fields}}}


def output(name, reads):
    return {"namespace": NS, "name": name, "facets": {"columnLineage": column_lineage(reads)}}


def run_record(store, reader):
    reads = fact_reads(store)
    sheet = make_sheet(store, reader, reads)
    facts = [r["id"] for r in sheet["rows"]]
    extra = {"coach": ["limit"], "doctor": ["limit", "record"]}.get(reader, [])
    inputs = report_inputs(reads)
    outputs = [output(f"sheet.{f}", reads[f]) for f in facts + extra]
    outputs += [output(f"report.{r['name']}", inputs[r["name"]]) for r in readable_reports(reads, reader)]
    tables = sorted({f["name"] for o in outputs
                     for f in o["facets"]["columnLineage"]["fields"]["value"]["inputFields"]})
    return {
        "eventType": "COMPLETE",
        "eventTime": RULES["now"] + ":00Z",
        "run": {"runId": str(uuid.UUID(bytes=hashlib.sha256(to_bytes(sheet)).digest()[:16], version=4))},
        "job": {"namespace": NS, "name": f"sheet_for_{reader}"},
        "inputs": [{"namespace": NS, "name": t} for t in tables],
        "outputs": outputs,
        "producer": PRODUCER,
        "schemaURL": EVENT,
    }
