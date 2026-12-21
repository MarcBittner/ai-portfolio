from django.db import IntegrityError, transaction
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .billing import period_bounds
from .models import BillingRun, Customer, Invoice, Payment, Plan, PlanAssignment
from .seed import seed
from .serializers import (
    BillingRunRequest,
    CustomerSerializer,
    InvoiceSerializer,
    PaymentEvent,
    PlanSwitch,
    RunSerializer,
)
from .tasks import run_billing_cycle


@api_view(["GET"])
def customers(_request):
    return Response(CustomerSerializer(Customer.objects.order_by("account_no"), many=True).data)


@api_view(["GET"])
def invoices(request):
    qs = Invoice.objects.select_related("customer").prefetch_related("lines").order_by("customer__account_no", "period")
    if acct := request.query_params.get("account_no"):
        qs = qs.filter(customer__account_no=acct)
    return Response(InvoiceSerializer(qs, many=True).data)


@api_view(["POST"])
def billing_runs(request):
    body = BillingRunRequest(data=request.data)
    body.is_valid(raise_exception=True)
    run_id = run_billing_cycle.delay(body.validated_data["period"]).get()
    return Response(RunSerializer(BillingRun.objects.get(id=run_id)).data, status=201)


@api_view(["POST"])
def payment_webhook(request):
    body = PaymentEvent(data=request.data)
    body.is_valid(raise_exception=True)
    d = body.validated_data
    try:
        customer = Customer.objects.get(account_no=d["account_no"])
    except Customer.DoesNotExist:
        return Response({"error": "unknown account"}, status=404)
    try:
        with transaction.atomic():
            Payment.objects.create(event_id=d["event_id"], customer=customer, amount_cents=d["amount_cents"])
    except IntegrityError:
        return Response({"duplicate": True, "event_id": d["event_id"]}, status=200)
    return Response({"duplicate": False, "event_id": d["event_id"]}, status=201)


@api_view(["POST"])
def switch_plan(request, account_no):
    body = PlanSwitch(data=request.data)
    body.is_valid(raise_exception=True)
    d = body.validated_data
    try:
        customer = Customer.objects.get(account_no=account_no)
        plan = Plan.objects.get(code=d["plan"])
    except (Customer.DoesNotExist, Plan.DoesNotExist):
        return Response({"error": "unknown customer or plan"}, status=404)
    effective = d["effective"]
    billed = [p for p in customer.invoices.values_list("period", flat=True) if period_bounds(p)[1] >= effective]
    if billed:
        return Response({"error": f"period {billed[0]} is already invoiced; switch must start after it"}, status=409)
    PlanAssignment.objects.update_or_create(customer=customer, start=effective, defaults={"plan": plan})
    return Response(CustomerSerializer(customer).data)


@api_view(["POST"])
def reset(_request):
    seed()
    return Response({"ok": True})
