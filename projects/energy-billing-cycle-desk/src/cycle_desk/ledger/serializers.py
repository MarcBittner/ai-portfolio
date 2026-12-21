from django.db.models import Sum
from rest_framework import serializers

from .models import BillingRun, Customer, Invoice, InvoiceLine


class LineSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoiceLine
        fields = ["kind", "description", "amount_cents", "plan_code"]


class InvoiceSerializer(serializers.ModelSerializer):
    lines = LineSerializer(many=True, read_only=True)
    account_no = serializers.CharField(source="customer.account_no")
    customer_name = serializers.CharField(source="customer.name")

    class Meta:
        model = Invoice
        fields = ["id", "account_no", "customer_name", "period", "total_cents", "estimated_days", "lines"]


class CustomerSerializer(serializers.ModelSerializer):
    plan = serializers.SerializerMethodField()
    billed_cents = serializers.SerializerMethodField()
    paid_cents = serializers.SerializerMethodField()
    balance_cents = serializers.SerializerMethodField()

    class Meta:
        model = Customer
        fields = ["id", "account_no", "name", "plan", "billed_cents", "paid_cents", "balance_cents"]

    def get_plan(self, c):
        a = c.assignments.select_related("plan").order_by("-start").first()
        return {"code": a.plan.code, "name": a.plan.name, "since": a.start.isoformat()}

    def get_billed_cents(self, c):
        return c.invoices.aggregate(t=Sum("total_cents"))["t"] or 0

    def get_paid_cents(self, c):
        return c.payments.aggregate(t=Sum("amount_cents"))["t"] or 0

    def get_balance_cents(self, c):
        return self.get_billed_cents(c) - self.get_paid_cents(c)


class RunSerializer(serializers.ModelSerializer):
    class Meta:
        model = BillingRun
        fields = ["id", "period", "invoices_created", "invoices_skipped", "failures"]


class BillingRunRequest(serializers.Serializer):
    period = serializers.RegexField(r"^\d{4}-(0[1-9]|1[0-2])$")


class PaymentEvent(serializers.Serializer):
    event_id = serializers.CharField(max_length=64)
    account_no = serializers.CharField(max_length=16)
    amount_cents = serializers.IntegerField(min_value=1)


class PlanSwitch(serializers.Serializer):
    plan = serializers.CharField()
    effective = serializers.DateField()
