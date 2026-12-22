from django.db import models


class ObjectType(models.Model):
    name = models.SlugField(max_length=30, unique=True)
    fields = models.JSONField()
