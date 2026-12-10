from django.db import models


class Author(models.Model):
    name = models.CharField(max_length=80)


class Document(models.Model):
    title = models.CharField(max_length=120)
    author = models.ForeignKey(Author, on_delete=models.CASCADE)
    updated = models.IntegerField(db_index=True)


class DocumentStep(models.Model):
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="steps")
    position = models.IntegerField()
    text = models.CharField(max_length=200)


class View(models.Model):
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="views")
    completed = models.BooleanField()
