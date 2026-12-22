from contextlib import contextmanager

import strawberry
from graphql import GraphQLError
from strawberry.extensions import MaxAliasesLimiter, QueryDepthLimiter

from . import rules, seed, services, telemetry
from .models import Patient


@contextmanager
def domain_errors():
    try:
        yield
    except rules.Rejected as error:
        raise GraphQLError(str(error), extensions={"code": "REJECTED"}) from None


@strawberry.type
class Lesson:
    week: int
    title: str
    body: str
    done: bool


@strawberry.type
class Night:
    date: str
    minutes_in_bed: int
    minutes_asleep: int


@strawberry.type
class Score:
    week: int
    score: int
    severity: str


@strawberry.type
class SleepWindow:
    bedtime: str
    wake_time: str
    minutes: int
    efficiency: int | None
    nights: int
    next_change: int
    reason: str


@strawberry.type
class PatientSession:
    record: strawberry.Private[Patient]
    id: strawberry.ID
    name: str
    week: int
    weeks: int

    @strawberry.field
    def lesson(self) -> Lesson:
        title, body = rules.LESSONS[self.record.week - 1]
        done = self.record.lessons.filter(week=self.record.week).exists()
        return Lesson(week=self.record.week, title=title, body=body, done=done)

    @strawberry.field
    def checked_in_this_week(self) -> bool:
        return self.record.check_ins.filter(week=self.record.week).exists()

    @strawberry.field
    def sleep_window(self) -> SleepWindow:
        p = self.record
        advice = services.advice(p)
        return SleepWindow(
            bedtime=rules.bedtime(p.wake_time, p.window_minutes), wake_time=p.wake_time, minutes=p.window_minutes,
            efficiency=advice.efficiency, nights=advice.nights, next_change=advice.change, reason=advice.reason,
        )

    @strawberry.field
    def nights(self) -> list[Night]:
        return [Night(date=n.date.isoformat(), minutes_in_bed=n.minutes_in_bed, minutes_asleep=n.minutes_asleep)
                for n in list(self.record.nights.all())[-7:]]

    @strawberry.field
    def scores(self) -> list[Score]:
        return [Score(week=c.week, score=c.isi_score, severity=rules.severity(c.isi_score))
                for c in self.record.check_ins.all()]


def session(p: Patient) -> PatientSession:
    return PatientSession(record=p, id=strawberry.ID(str(p.pk)), name=p.name, week=p.week, weeks=rules.WEEKS)


@strawberry.type
class OutcomeRow:
    id: strawberry.ID
    name: str
    sponsor: str
    week: int
    baseline: int | None
    latest: int | None
    status: str
    nights_logged: int
    flags: list[str]


@strawberry.type
class PartnerLine:
    sponsor: str
    enrolled: int
    measured: int
    suppressed: bool
    mean_change: float | None
    responder_percent: int | None
    remission_percent: int | None


@strawberry.type
class OperationHealth:
    name: str
    calls: int
    rejected: int
    errors: int
    p95_ms: float


@strawberry.type
class AccessHealth:
    target_percent: float
    success_percent: float | None
    operations: list[OperationHealth]


@strawberry.type
class Saved:
    patient: PatientSession
    duplicate: bool


@strawberry.type
class Query:
    @strawberry.field
    def patients(self) -> list[PatientSession]:
        return [session(p) for p in Patient.objects.order_by("id")[:40]]

    @strawberry.field
    def patient(self, id: strawberry.ID) -> PatientSession:
        with domain_errors():
            return session(services.patient(int_id(id)))

    @strawberry.field
    def outcomes(self) -> list[OutcomeRow]:
        return [OutcomeRow(**{**row, "id": strawberry.ID(str(row["id"]))}) for row in services.cohort()]

    @strawberry.field
    def partner_report(self) -> list[PartnerLine]:
        return [PartnerLine(**line) for line in services.partner_report()]

    @strawberry.field
    def access_health(self) -> AccessHealth:
        summary = telemetry.summary()
        operations = [OperationHealth(**o) for o in summary.pop("operations")]
        return AccessHealth(operations=operations, **summary)


def int_id(value: strawberry.ID) -> int:
    if not value.isdigit() or len(value) > 9:
        raise rules.Rejected("No such patient.")
    return int(value)


@strawberry.type
class Mutation:
    @strawberry.mutation
    def log_night(self, patient_id: strawberry.ID, minutes_in_bed: int, minutes_asleep: int, key: str) -> Saved:
        with domain_errors():
            pid = int_id(patient_id)
            duplicate = services.log_night(pid, minutes_in_bed, minutes_asleep, key)
            return Saved(patient=session(services.patient(pid)), duplicate=duplicate)

    @strawberry.mutation
    def submit_check_in(
        self, patient_id: strawberry.ID, week: int, sleep: list[int], mood: list[int], key: str
    ) -> Saved:
        with domain_errors():
            pid = int_id(patient_id)
            duplicate = services.submit_check_in(pid, week, sleep, mood, key)
            return Saved(patient=session(services.patient(pid)), duplicate=duplicate)

    @strawberry.mutation
    def complete_lesson(self, patient_id: strawberry.ID, week: int) -> Saved:
        with domain_errors():
            pid = int_id(patient_id)
            services.complete_lesson(pid, week)
            return Saved(patient=session(services.patient(pid)), duplicate=False)

    @strawberry.mutation
    def reset_sample_data(self) -> bool:
        seed.reset()
        return True


schema = strawberry.Schema(
    query=Query,
    mutation=Mutation,
    extensions=[lambda: QueryDepthLimiter(max_depth=6), lambda: MaxAliasesLimiter(max_alias_count=5)],
)
