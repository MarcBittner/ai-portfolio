from django.db import models


class Document(models.Model):
    source = models.CharField(max_length=60)
    seen_in = models.TextField(default="")
    title = models.TextField()
    body = models.TextField()
    published = models.CharField(max_length=40)
    issuer = models.CharField(max_length=120)
    number = models.CharField(max_length=80)
    content_hash = models.CharField(max_length=32, unique=True)
    enrichment = models.TextField(default="")

    class Meta:
        app_label = "policyflow"
