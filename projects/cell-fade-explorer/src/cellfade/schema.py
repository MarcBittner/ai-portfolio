import graphene
import numpy as np
from graphql import GraphQLError

from cellfade import signals
from cellfade.models import Cell, Cycle, Finding
from cellfade.seed import seed_of
from cellfade.summary import summarize

MAX_FINDINGS = 40


class Method(graphene.Enum):
    MIN_MAX = "min_max"
    EVERY_NTH = "every_nth"


class CellType(graphene.ObjectType):
    name = graphene.String(required=True)
    supplier = graphene.String(required=True)
    chemistry = graphene.String(required=True)
    temperature_c = graphene.Int(required=True)
    charge_c_rate = graphene.Float(required=True)
    retention_pct = graphene.Float(required=True)
    resistance_growth_pct = graphene.Float(required=True)
    knee_cycle = graphene.Int()
    end_of_life_cycle = graphene.Int()
    dropout_cycles = graphene.List(graphene.NonNull(graphene.Int), required=True)


class FadeSeries(graphene.ObjectType):
    cell = graphene.String(required=True)
    cycles = graphene.List(graphene.NonNull(graphene.Int), required=True)
    retention_pct = graphene.List(graphene.NonNull(graphene.Float), required=True)


class Trace(graphene.ObjectType):
    seconds = graphene.List(graphene.NonNull(graphene.Float), required=True)
    volts = graphene.List(graphene.NonNull(graphene.Float), required=True)
    amps = graphene.List(graphene.NonNull(graphene.Float), required=True)
    samples_in_window = graphene.Int(required=True)
    dip_mv = graphene.Float(required=True)
    dip_shown_mv = graphene.Float(required=True)
    dip_at_seconds = graphene.Float(required=True)


class Curve(graphene.ObjectType):
    cycle = graphene.Int(required=True)
    volts = graphene.List(graphene.NonNull(graphene.Float), required=True)
    dq_dv = graphene.List(graphene.NonNull(graphene.Float), required=True)


class FindingType(graphene.ObjectType):
    cell = graphene.String(required=True)
    cycle_number = graphene.Int(required=True)
    note = graphene.String(required=True)


def find_cycle(cell, number):
    row = Cycle.objects.select_related("cell").filter(cell__name=cell, number=number).first()
    if row is None:
        raise GraphQLError(f"No cycle {number} for cell {cell}.")
    return row


def finding_out(f):
    return FindingType(cell=f.cell.name, cycle_number=f.cycle_number, note=f.note)


class Query(graphene.ObjectType):
    cells = graphene.List(graphene.NonNull(CellType), required=True)
    fade = graphene.List(graphene.NonNull(FadeSeries), required=True,
                         cells=graphene.List(graphene.NonNull(graphene.String), required=True))
    trace = graphene.Field(Trace, required=True, cell=graphene.String(required=True), cycle=graphene.Int(required=True),
                           start=graphene.Float(), end=graphene.Float(), points=graphene.Int(default_value=2000),
                           method=Method(default_value="min_max"))
    dq_dv = graphene.List(graphene.NonNull(Curve), required=True, cell=graphene.String(required=True),
                          cycles=graphene.List(graphene.NonNull(graphene.Int), required=True))
    findings = graphene.List(graphene.NonNull(FindingType), required=True)

    def resolve_cells(self, info):
        return [CellType(name=c.name, supplier=c.supplier, chemistry=c.chemistry, temperature_c=c.temperature_c,
                         charge_c_rate=c.charge_c_rate, **summarize(c)) for c in Cell.objects.order_by("name")]

    def resolve_fade(self, info, cells):
        out = []
        for cell in Cell.objects.filter(name__in=cells[:8]).order_by("name"):
            rows = list(cell.cycles.values_list("number", "discharge_ah"))
            out.append(FadeSeries(cell=cell.name, cycles=[n for n, _ in rows],
                                  retention_pct=[round(100 * q / cell.capacity_ah, 3) for _, q in rows]))
        return out

    def resolve_trace(self, info, cell, cycle, points, method, start=None, end=None):
        row = find_cycle(cell, cycle)
        seconds, volts, amps = signals.cycle_trace(
            seed_of(cell), cycle, row.discharge_ah, row.resistance_mohm, row.cell.capacity_ah,
            row.cell.charge_c_rate, row.dropout)
        lo = 0 if start is None else int(np.searchsorted(seconds, start))
        hi = seconds.size if end is None else int(np.searchsorted(seconds, end, side="right"))
        if hi - lo < 2:
            raise GraphQLError("The time window holds fewer than two samples.")
        window = volts[lo:hi]
        points = max(200, min(points, 4000))
        method = getattr(method, "value", method)
        pick = signals.min_max if method == "min_max" else signals.every_nth
        keep = pick(window, points)
        at, depth = signals.sharpest_dip(window)
        shown = signals.dip_on_chart(window, keep, at) if depth else 0.0
        keep = keep + lo
        return Trace(seconds=seconds[keep].tolist(), volts=np.round(volts[keep], 4).tolist(),
                     amps=np.round(amps[keep], 3).tolist(), samples_in_window=hi - lo,
                     dip_mv=round(depth * 1000, 1), dip_shown_mv=round(shown * 1000, 1),
                     dip_at_seconds=float(seconds[lo + at]))

    def resolve_dq_dv(self, info, cell, cycles):
        out = []
        for number in cycles[:3]:
            row = find_cycle(cell, number)
            v, d = signals.dq_dv(seed_of(cell), number, row.discharge_ah, row.resistance_mohm, row.cell.capacity_ah)
            out.append(Curve(cycle=number, volts=np.round(v, 3).tolist(), dq_dv=np.round(d, 3).tolist()))
        return out

    def resolve_findings(self, info):
        return [finding_out(f) for f in Finding.objects.select_related("cell")[:MAX_FINDINGS]]


class SaveFinding(graphene.Mutation):
    class Arguments:
        cell = graphene.String(required=True)
        cycle = graphene.Int(required=True)
        note = graphene.String(required=True)

    finding = graphene.Field(FindingType, required=True)

    def mutate(self, info, cell, cycle, note):
        note = note.strip()
        if not 1 <= len(note) <= 200:
            raise GraphQLError("A note needs 1 to 200 characters.")
        row = find_cycle(cell, cycle)
        saved = Finding.objects.create(cell=row.cell, cycle_number=cycle, note=note)
        # Visitors share one list, so keep it short.
        stale = Finding.objects.values_list("id", flat=True)[MAX_FINDINGS:]
        Finding.objects.filter(id__in=list(stale)).delete()
        return SaveFinding(finding=finding_out(saved))


class Mutation(graphene.ObjectType):
    save_finding = SaveFinding.Field()


schema = graphene.Schema(query=Query, mutation=Mutation)
