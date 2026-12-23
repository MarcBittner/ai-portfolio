from django.db import transaction

from . import ingest
from .models import Hole, Interval, Rejected, SourceFile


def _state():
    holes = {h.hole_id: h for h in Hole.objects.all()}
    samples, intervals = set(), {}
    for hole_id, sample, a, b in Interval.objects.values_list("hole__hole_id", "sample_id", "from_m", "to_m"):
        samples.add(sample)
        intervals.setdefault(hole_id, []).append((a, b))
    return holes, samples, intervals


def _store(source, row, record, holes, samples, intervals):
    hole_id = record.pop("hole_id")
    Interval.objects.create(hole=holes[hole_id], source=source, row=row, **record)
    samples.add(record["sample_id"])
    intervals.setdefault(hole_id, []).append((record["from_m"], record["to_m"]))


@transaction.atomic
def load(slug: str) -> None:
    source = SourceFile.objects.select_for_update().get(slug=slug)
    if source.loaded:
        return
    mapping, rows = ingest.read(source.text)
    holes, samples, intervals = _state()
    # Row 1 is the header, so data rows start at 2, matching what a spreadsheet shows.
    for row, raw in enumerate(rows, start=2):
        record, reason = ingest.check(raw, mapping, set(holes), samples, intervals)
        if reason:
            Rejected.objects.create(source=source, row=row, raw=raw, reason=reason)
        else:
            _store(source, row, record, holes, samples, intervals)
    source.loaded, source.rows_in, source.mapping = True, len(rows), mapping
    source.save()


@transaction.atomic
def fix(rejected_id: int, values: dict) -> str:
    """Re-run the same checks on an edited row. Returns "" when it loads, else the new reason."""
    held = Rejected.objects.select_related("source").get(pk=rejected_id)
    raw = {k: str(values.get(k, v))[:60] for k, v in held.raw.items()}
    holes, samples, intervals = _state()
    record, reason = ingest.check(raw, held.source.mapping, set(holes), samples, intervals)
    if reason:
        held.raw, held.reason = raw, reason
        held.save()
        return reason
    changed = ", ".join(f"{k} was {held.raw[k]!r}" for k in raw if raw[k] != held.raw[k])
    if changed:
        record["flags"] = "; ".join(filter(None, [record["flags"], f"Corrected by hand: {changed}"]))[:200]
    _store(held.source, held.row, record, holes, samples, intervals)
    held.delete()
    return ""
