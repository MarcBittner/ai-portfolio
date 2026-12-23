from django.db import models


class Hole(models.Model):
    hole_id = models.CharField(max_length=12, unique=True)
    prospect = models.CharField(max_length=40)
    easting = models.FloatField()
    northing = models.FloatField()


class SourceFile(models.Model):
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=80)
    sender = models.CharField(max_length=80)
    text = models.TextField()
    loaded = models.BooleanField(default=False)
    rows_in = models.IntegerField(default=0)
    mapping = models.JSONField(default=list)


class Interval(models.Model):
    hole = models.ForeignKey(Hole, on_delete=models.CASCADE, related_name="intervals")
    source = models.ForeignKey(SourceFile, on_delete=models.CASCADE)
    row = models.IntegerField()
    sample_id = models.CharField(max_length=30, unique=True)
    from_m = models.FloatField()
    to_m = models.FloatField()
    cu_pct = models.FloatField(null=True)
    co_pct = models.FloatField(null=True)
    ni_pct = models.FloatField(null=True)
    flags = models.CharField(max_length=200, blank=True)


class Rejected(models.Model):
    source = models.ForeignKey(SourceFile, on_delete=models.CASCADE, related_name="rejected")
    row = models.IntegerField()
    raw = models.JSONField()
    reason = models.CharField(max_length=200)


class Note(models.Model):
    hole = models.ForeignKey(Hole, on_delete=models.CASCADE)
    depth_m = models.IntegerField()
    author = models.CharField(max_length=40)
    text = models.TextField()
