from django.db import models


class Program(models.Model):
    code = models.SlugField(unique=True)
    name = models.CharField(max_length=120)
    school = models.CharField(max_length=120)


class ProgramVersion(models.Model):
    program = models.ForeignKey(Program, models.CASCADE, related_name="versions")
    number = models.PositiveIntegerField()
    settings = models.JSONField()
    note = models.CharField(max_length=200)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["program", "number"], name="one_version_number")]


class Application(models.Model):
    ref = models.CharField(max_length=16, unique=True)
    program = models.ForeignKey(Program, models.CASCADE)
    applicant = models.CharField(max_length=80)
    facts = models.JSONField()
    status = models.CharField(max_length=20, default="new")
    decision = models.JSONField(null=True)
    accepted_on = models.DateField(null=True)
    self_certified_on = models.DateField(null=True)
    final_disclosed_on = models.DateField(null=True)


class Loan(models.Model):
    ref = models.CharField(max_length=16, unique=True)
    program = models.ForeignKey(Program, models.CASCADE)
    borrower = models.CharField(max_length=80)
    principal_cents = models.BigIntegerField()
    deferred_interest_cents = models.BigIntegerField()
    rate_bps = models.PositiveIntegerField()
    installment_cents = models.BigIntegerField()
    disbursed_on = models.DateField()
    first_due_on = models.DateField()


class LedgerEntry(models.Model):
    """Append only. Balances are computed from these rows and are never stored."""

    loan = models.ForeignKey(Loan, models.CASCADE, related_name="entries")
    kind = models.CharField(max_length=20)
    on = models.DateField()
    amount_cents = models.BigIntegerField(default=0)
    reference = models.CharField(max_length=40, null=True, unique=True)


class AuditEvent(models.Model):
    subject = models.CharField(max_length=40)
    action = models.CharField(max_length=60)
    detail = models.CharField(max_length=300)
