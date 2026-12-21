from datetime import date, timedelta

from django.db import transaction

from .models import BillingRun, Customer, MeterRead, Payment, Plan, PlanAssignment

PLANS = [
    ("FIX12", "Fixed 12 month", 119, 995),
    ("FLEX", "Month to month", 142, 0),
    ("GREEN24", "Green 24 month", 124, 495),
]
CUSTOMERS = [
    ("1001", "Alder Street Bakery", "FIX12", 21000),
    ("1002", "Birch Hollow Apartments", "FLEX", 17500),
    ("1003", "Cedar Point Dental", "GREEN24", 14200),
    ("1004", "Dunmore Cold Storage", "FIX12", 38000),
    ("1005", "Elm Park Laundromat", "FLEX", 26500),
]
MISSING = {"1003": {date(2026, 11, d) for d in (10, 11, 12)}}
SWITCH = {"1002": ("FIX12", date(2026, 11, 16))}


@transaction.atomic
def seed():
    for model in (Payment, BillingRun, MeterRead, PlanAssignment, Customer, Plan):
        model.objects.all().delete()
    plans = {code: Plan.objects.create(code=code, name=name, rate_mills=r, base_fee_cents=b) for code, name, r, b in PLANS}
    for acct, name, plan, daily_wh in CUSTOMERS:
        c = Customer.objects.create(account_no=acct, name=name)
        PlanAssignment.objects.create(customer=c, plan=plans[plan], start=date(2026, 10, 1))
        if acct in SWITCH:
            code, start = SWITCH[acct]
            PlanAssignment.objects.create(customer=c, plan=plans[code], start=start)
        for n in range(30):
            day = date(2026, 11, 1) + timedelta(days=n)
            if day in MISSING.get(acct, set()):
                continue
            MeterRead.objects.create(customer=c, day=day, wh=daily_wh + (n % 7) * 400)
