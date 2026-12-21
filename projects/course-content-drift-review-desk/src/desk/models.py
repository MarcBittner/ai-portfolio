from django.db import models


class Fact(models.Model):
    key = models.CharField(max_length=40, unique=True)
    label = models.CharField(max_length=80)
    pattern = models.CharField(max_length=200)
    current_value = models.CharField(max_length=40)


class Course(models.Model):
    title = models.CharField(max_length=120)


class Lesson(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="lessons")
    kind = models.CharField(max_length=12, default="lesson")
    title = models.CharField(max_length=120)
    body = models.TextField()


class Suggestion(models.Model):
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name="suggestions")
    fact = models.ForeignKey(Fact, on_delete=models.CASCADE)
    found_value = models.CharField(max_length=40)
    new_value = models.CharField(max_length=40)
    before = models.TextField()
    draft = models.TextField()
    draft_source = models.CharField(max_length=40, default="rule")
    draft_label = models.CharField(max_length=160, default="Rule-based edit: only the value changes")
    status = models.CharField(max_length=12, default="pending")
    created = models.DateTimeField(auto_now_add=True)


class Job(models.Model):
    kind = models.CharField(max_length=20)
    status = models.CharField(max_length=10, default="queued")
    result = models.TextField(default="")
    created = models.DateTimeField(auto_now_add=True)


class AuditEntry(models.Model):
    suggestion = models.ForeignKey(Suggestion, on_delete=models.CASCADE)
    action = models.CharField(max_length=12)
    note = models.CharField(max_length=200, default="")
    at = models.DateTimeField(auto_now_add=True)
