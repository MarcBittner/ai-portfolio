from datetime import date

from django.core.management.base import BaseCommand
from django.db import transaction

from loandesk import rules
from loandesk.models import Application, AuditEvent, LedgerEntry, Loan, Program, ProgramVersion

NURSING = {"states": ["MA", "NH", "NY", "PA"], "min_score": 660, "max_dti": 45, "annual_limit": 2_000_000,
           "rate_bps": 825, "fee_bps": 300, "term_months": 120, "deferral_months": 18}
ALLIED = {"states": ["IL", "IN", "OH", "WI"], "min_score": 640, "max_dti": 50, "annual_limit": 1_500_000,
          "rate_bps": 790, "fee_bps": 200, "term_months": 84, "deferral_months": 12}

# ref, program, name, state, enrollment, cost, other aid, requested, score, cosigner, dti
APPLICATIONS = [
    ("APP-2041", 0, "Dana Whitfield", "MA", "half_time_or_more", 38000, 14000, 18000, 712, None, 28),
    ("APP-2042", 0, "Luis Ferrer", "NH", "half_time_or_more", 38000, 26000, 18000, 701, None, 31),
    ("APP-2043", 0, "Priya Raman", "NY", "half_time_or_more", 42000, 9000, 20000, 668, None, 37),
    ("APP-2044", 0, "Marcus Bell", "NJ", "half_time_or_more", 36000, 10000, 15000, 731, None, 22),
    ("APP-2045", 0, "Hannah Cho", "PA", "half_time_or_more", 39000, 12000, 16000, 612, None, 52),
    ("APP-2046", 0, "Owen Pratt", "MA", "unverified", 37000, 8000, 12000, 644, 745, 33),
    ("APP-2047", 1, "Sofia Marin", "OH", "half_time_or_more", 24000, 6000, 12500, 655, None, 40),
    ("APP-2048", 1, "Terrence Okafor", "WI", "less_than_half_time", 14000, 2000, 8000, 690, None, 25),
]
# ref, program, name, amount, first due, months paid
LOANS = [
    ("LN-1001", 0, "Alex Romero", 18000, date(2026, 3, 5), 9),
    ("LN-1002", 0, "Bianca Osei", 20000, date(2026, 4, 5), 7),
    ("LN-1003", 0, "Caleb Nguyen", 15500, date(2026, 2, 5), 8),
    ("LN-1004", 0, "Devi Shah", 19000, date(2026, 5, 5), 4),
    ("LN-1005", 0, "Eli Brandt", 12000, date(2026, 1, 5), 7),
    ("LN-1006", 1, "Farah Haddad", 12000, date(2026, 4, 12), 8),
    ("LN-1007", 1, "Gabe Lindqvist", 9500, date(2026, 6, 12), 6),
    ("LN-1008", 1, "Ines Carvalho", 14000, date(2026, 3, 12), 7),
]


class Command(BaseCommand):
    help = "Replace all data with the invented demo data."

    @transaction.atomic
    def handle(self, *args, **options):
        for model in (AuditEvent, LedgerEntry, Loan, Application, ProgramVersion, Program):
            model.objects.all().delete()
        programs = []
        for code, name, school, config in (
            ("nursing-bridge", "Nursing Bridge Loan", "Northfield College of Nursing", NURSING),
            ("allied-health", "Allied Health Loan", "Lakeside Technical Institute", ALLIED),
        ):
            p = Program.objects.create(code=code, name=name, school=school)
            ProgramVersion.objects.create(program=p, number=1, settings=config, note="Program launch")
            programs.append(p)
        for ref, i, name, state, enrol, cost, aid, asked, score, cosigner, dti in APPLICATIONS:
            Application.objects.create(ref=ref, program=programs[i], applicant=name, facts={
                "state": state, "enrollment": enrol, "cost_of_attendance": cost * 100, "other_aid": aid * 100,
                "requested": asked * 100, "credit_score": score, "cosigner_score": cosigner, "debt_to_income": dti})
        for ref, i, name, amount, first_due, months in LOANS:
            config = (NURSING, ALLIED)[i]
            deferred = round(amount * 100 * config["rate_bps"] / 120000 * config["deferral_months"])
            installment = rules.annuity(amount * 100 + deferred, config["rate_bps"], config["term_months"])
            loan = Loan.objects.create(
                ref=ref, program=programs[i], borrower=name, principal_cents=amount * 100,
                rate_bps=config["rate_bps"], installment_cents=installment, deferred_interest_cents=deferred,
                disbursed_on=rules.add_months(first_due, -config["deferral_months"] - 1), first_due_on=first_due)
            LedgerEntry.objects.bulk_create([
                LedgerEntry(loan=loan, kind="payment", on=rules.add_months(first_due, m), amount_cents=installment,
                            reference=f"PAY-{ref[3:]}-{m + 1:02d}") for m in range(months)])
