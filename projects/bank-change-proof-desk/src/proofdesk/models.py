import secrets
import uuid

from django.db import models


def new_token() -> str:
    return secrets.token_urlsafe(24)


class Desk(models.Model):
    """One visitor's copy of the cases."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    api_key = models.CharField(max_length=64, unique=True, default=new_token)
    created = models.DateTimeField(auto_now_add=True, db_index=True)


class Case(models.Model):
    desk = models.ForeignKey(Desk, on_delete=models.CASCADE, related_name="cases")
    payee = models.CharField(max_length=120)
    amount = models.BigIntegerField()
    story = models.TextField(blank=True)
    account = models.CharField(max_length=60)
    old_account = models.CharField(max_length=60, blank=True)
    signers = models.JSONField(default=list)
    link_channel = models.CharField(max_length=30, blank=True)
    link_token = models.CharField(max_length=64, unique=True, default=new_token)
    link_used = models.BooleanField(default=True)
    # What the other side answers in the sample cases. Empty for a visitor's own case: they enter the answer.
    script = models.JSONField(default=dict)
    version = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["id"]


class Channel(models.Model):
    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name="channels")
    key = models.CharField(max_length=30)
    label = models.CharField(max_length=80)
    set_by = models.CharField(max_length=30, blank=True)
    set_days_ago = models.PositiveIntegerField(default=9999)
    fixed = models.BooleanField(default=False)

    class Meta:
        ordering = ["id"]
        constraints = [models.UniqueConstraint(fields=["case", "key"], name="one_channel_per_key")]


class Check(models.Model):
    """Answers are added, never edited: a new answer is a new row."""

    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name="checks")
    kind = models.CharField(max_length=20)
    channel = models.CharField(max_length=30)
    result = models.CharField(max_length=20)
    account = models.CharField(max_length=60)
    speaker = models.CharField(max_length=80, blank=True)
    detail = models.TextField(blank=True)

    class Meta:
        ordering = ["id"]


class Event(models.Model):
    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name="events")
    at = models.DateTimeField(auto_now_add=True)
    text = models.TextField()

    class Meta:
        ordering = ["-id"]
