from django.db import models


class ClassSession(models.Model):
    release = models.CharField(max_length=6)
    title = models.CharField(max_length=60)
    when = models.CharField(max_length=30)
    coach = models.CharField(max_length=40)
    capacity = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ["id"]


class Booking(models.Model):
    BOOKED, WAITLISTED, CANCELLED = "booked", "waitlisted", "cancelled"

    session = models.ForeignKey(ClassSession, on_delete=models.CASCADE, related_name="bookings")
    name = models.CharField(max_length=60)
    email = models.CharField(max_length=120)
    seats = models.PositiveSmallIntegerField(default=1)
    status = models.CharField(max_length=10, default=BOOKED)

    class Meta:
        ordering = ["id"]
