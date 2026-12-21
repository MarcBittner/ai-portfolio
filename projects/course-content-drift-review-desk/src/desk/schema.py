import graphene

from . import services
from .models import AuditEntry, Course, Fact, Job, Suggestion


class FactType(graphene.ObjectType):
    id = graphene.Int()
    key = graphene.String()
    label = graphene.String()
    current_value = graphene.String()


class SuggestionType(graphene.ObjectType):
    id = graphene.Int()
    lesson_id = graphene.Int()
    lesson_title = graphene.String()
    course_title = graphene.String()
    kind = graphene.String()
    fact_label = graphene.String()
    found_value = graphene.String()
    new_value = graphene.String()
    before = graphene.String()
    draft = graphene.String()
    draft_source = graphene.String()
    draft_label = graphene.String()
    status = graphene.String()


class LessonType(graphene.ObjectType):
    id = graphene.Int()
    kind = graphene.String()
    title = graphene.String()
    body = graphene.String()
    pending = graphene.Int()


class CourseType(graphene.ObjectType):
    id = graphene.Int()
    title = graphene.String()
    lessons = graphene.List(LessonType)
    pending = graphene.Int()


class AuditType(graphene.ObjectType):
    id = graphene.Int()
    action = graphene.String()
    lesson_title = graphene.String()
    note = graphene.String()


class JobType(graphene.ObjectType):
    id = graphene.Int()
    kind = graphene.String()
    status = graphene.String()
    result = graphene.String()


def suggestion_dict(s: Suggestion) -> dict:
    return {
        "id": s.pk, "lesson_id": s.lesson_id, "lesson_title": s.lesson.title,
        "course_title": s.lesson.course.title, "kind": s.lesson.kind,
        "fact_label": s.fact.label, "found_value": s.found_value, "new_value": s.new_value,
        "before": s.before, "draft": s.draft, "draft_source": s.draft_source,
        "draft_label": s.draft_label, "status": s.status,
    }


class Query(graphene.ObjectType):
    facts = graphene.List(FactType)
    suggestions = graphene.List(SuggestionType, status=graphene.String())
    courses = graphene.List(CourseType)
    audit = graphene.List(AuditType)
    jobs = graphene.List(JobType)

    def resolve_facts(root, info):
        return [{"id": f.pk, "key": f.key, "label": f.label, "current_value": f.current_value}
                for f in Fact.objects.order_by("id")]

    def resolve_suggestions(root, info, status=None):
        qs = Suggestion.objects.select_related("lesson__course", "fact").order_by("id")
        if status:
            qs = qs.filter(status=status)
        return [suggestion_dict(s) for s in qs]

    def resolve_courses(root, info):
        pending: dict[int, int] = {}
        for s in Suggestion.objects.filter(status="pending"):
            pending[s.lesson_id] = pending.get(s.lesson_id, 0) + 1
        out = []
        for c in Course.objects.order_by("id"):
            lessons = [{"id": ls.pk, "kind": ls.kind, "title": ls.title, "body": ls.body,
                        "pending": pending.get(ls.pk, 0)} for ls in c.lessons.order_by("id")]
            out.append({"id": c.pk, "title": c.title, "lessons": lessons,
                        "pending": sum(x["pending"] for x in lessons)})
        return out

    def resolve_audit(root, info):
        rows = AuditEntry.objects.select_related("suggestion__lesson").order_by("-id")[:20]
        return [{"id": a.pk, "action": a.action, "lesson_title": a.suggestion.lesson.title,
                 "note": a.note} for a in rows]

    def resolve_jobs(root, info):
        return [{"id": j.pk, "kind": j.kind, "status": j.status, "result": j.result}
                for j in Job.objects.order_by("-id")[:5]]


class Decide(graphene.Mutation):
    class Arguments:
        id = graphene.Int(required=True)
        approve = graphene.Boolean(required=True)

    ok = graphene.Boolean()
    error = graphene.String()

    def mutate(root, info, id, approve):
        try:
            services.decide(id, approve)
        except services.Conflict as exc:
            return Decide(ok=False, error=str(exc))
        except Suggestion.DoesNotExist:
            return Decide(ok=False, error="no such suggestion")
        return Decide(ok=True, error="")


class Mutation(graphene.ObjectType):
    decide = Decide.Field()


schema = graphene.Schema(query=Query, mutation=Mutation)
