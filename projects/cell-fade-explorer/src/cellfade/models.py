from django.db import models


class Cell(models.Model):
    name = models.CharField(max_length=16, unique=True)
    supplier = models.CharField(max_length=40)
    chemistry = models.CharField(max_length=16)
    capacity_ah = models.FloatField()
    temperature_c = models.IntegerField()
    charge_c_rate = models.FloatField()


class Cycle(models.Model):
    cell = models.ForeignKey(Cell, on_delete=models.CASCADE, related_name="cycles")
    number = models.IntegerField()
    discharge_ah = models.FloatField()
    coulombic_efficiency = models.FloatField()
    resistance_mohm = models.FloatField()
    max_temp_c = models.FloatField()
    dropout = models.BooleanField(default=False)

    class Meta:
        ordering = ["number"]
        constraints = [models.UniqueConstraint(fields=["cell", "number"], name="one_row_per_cycle")]


class Finding(models.Model):
    cell = models.ForeignKey(Cell, on_delete=models.CASCADE)
    cycle_number = models.IntegerField()
    note = models.CharField(max_length=200)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
