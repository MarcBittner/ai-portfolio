from django.db import transaction

from .models import AuditEntry, Course, Fact, Job, Lesson, Suggestion

FACTS = [
    ("price", "List price per seat", r"\$(\d+) per seat per month", "59"),
    ("trial", "Free trial length (days)", r"(\d+)-day free trial", "30"),
    ("refund", "Refund window (days)", r"refund within (\d+) days", "45"),
    ("sso", "Plan that includes SSO", r"SSO is included on the (\w+) plan", "Business"),
    ("support", "Support reply (business hours)", r"replies within (\d+) business hours", "4"),
]

COURSES = [
    ("Selling the platform", [
        ("lesson", "Pricing basics",
         "Our Team plan is $49 per seat per month. Every new account gets a 14-day free trial. "
         "Customers can ask for a refund within 30 days of purchase."),
        ("roleplay", "Handle the price objection",
         "Prospect: That seems like a lot.\n"
         "Rep: I understand. At $49 per seat per month you get everything on the Team plan. "
         "If you are not sure, start the 14-day free trial first."),
        ("lesson", "Trial FAQ",
         "Start the 30-day free trial from the pricing page. No card is needed."),
    ]),
    ("Onboarding enterprise customers", [
        ("lesson", "Security questions",
         "SSO is included on the Team plan. Security reviews usually take two weeks."),
        ("roleplay", "The SSO request",
         "Customer: Do we need to upgrade for SSO?\n"
         "Rep: SSO is included on the Team plan, so no upgrade is needed."),
    ]),
    ("Support playbook", [
        ("lesson", "Response times",
         "Support replies within 24 business hours on every plan. Escalate billing disputes at once."),
        ("lesson", "Refund calls",
         "Offer a refund within 30 days of purchase. Anything later needs manager approval."),
    ]),
]


@transaction.atomic
def seed(reset: bool = False) -> None:
    if reset:
        for model in (AuditEntry, Suggestion, Job, Lesson, Course, Fact):
            model.objects.all().delete()
    if Fact.objects.exists():
        return
    for key, label, pattern, value in FACTS:
        Fact.objects.create(key=key, label=label, pattern=pattern, current_value=value)
    for title, lessons in COURSES:
        course = Course.objects.create(title=title)
        for kind, ltitle, body in lessons:
            Lesson.objects.create(course=course, kind=kind, title=ltitle, body=body)
