from celery import shared_task
from django.db import transaction

from .billing import Segment, compute_bill, period_bounds
from .models import BillingRun, Customer, Invoice, InvoiceLine


def segments_for(customer):
    return [
        Segment(a.plan.code, a.plan.name, a.plan.rate_mills, a.plan.base_fee_cents, a.start)
        for a in customer.assignments.select_related("plan")
    ]


@shared_task
def run_billing_cycle(period: str) -> int:
    start, end = period_bounds(period)
    run = BillingRun.objects.create(period=period)
    existing = set(Invoice.objects.filter(period=period).values_list("customer_id", flat=True))
    for customer in Customer.objects.order_by("account_no"):
        if customer.id in existing:
            run.invoices_skipped += 1
            continue
        reads = {r.day: r.wh for r in customer.reads.filter(day__range=(start, end))}
        try:
            bill = compute_bill(segments_for(customer), reads, start, end)
        except ValueError as exc:
            run.failures.append({"account_no": customer.account_no, "reason": str(exc)})
            continue
        with transaction.atomic():
            invoice = Invoice.objects.create(
                customer=customer,
                period=period,
                run=run,
                total_cents=bill.total_cents,
                estimated_days=[d.isoformat() for d in bill.estimated_days],
            )
            InvoiceLine.objects.bulk_create(
                InvoiceLine(invoice=invoice, kind=ln.kind, description=ln.description,
                            amount_cents=ln.amount_cents, plan_code=ln.plan_code)
                for ln in bill.lines
            )
        run.invoices_created += 1
    run.save()
    return run.id
