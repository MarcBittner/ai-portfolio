from django.db import models


class CidrField(models.Field):
    def db_type(self, connection):
        return "cidr"

    def from_db_value(self, value, expression, connection):
        return None if value is None else str(value)
