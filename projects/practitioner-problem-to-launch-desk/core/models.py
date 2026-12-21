from django.db import models


class LogEntry(models.Model):
    session = models.CharField(max_length=40, db_index=True)
    problem = models.CharField(max_length=40)
    observation = models.CharField(max_length=400)
    decision = models.CharField(max_length=10)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
