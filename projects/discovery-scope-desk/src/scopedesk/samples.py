"""Three invented clients. No real business, person or figure."""

SAMPLES = {
    "maintenance": {"client": "a property repair firm (made up)", "notes": """\
Goal: the owner wants same-day answers to every repair request without hiring.
Tina types each request from the shared email inbox into the job system, 40 a day, 6 minutes each.
Tina checks the tenant history in a spreadsheet before booking, 40 a day, 3 minutes each.
Marco assigns a technician and schedules the visit in the job system, 35 a day, 4 minutes each.
Dana sends the quote to the landlord for work over the limit, 12 a week, 25 minutes each.
Dana handles complaints about missed visits, 5 a week, 30 minutes each.
Marco chases technicians for photos of finished jobs.
Invoices go into the accounting package on Fridays.
They can export a year of past requests."""},
    "billing": {"client": "a dental billing office (made up)", "notes": """\
Goal: fewer claims sent back by insurers.
Ana checks patient cover on insurer portals before each visit, 60 a day, 5 minutes each.
Ana copies visit codes from the practice software into each claim, 55 a day, 4 minutes each.
Ben submits each claim on the insurer portals, 55 a day, 3 minutes each.
Ben reads every rejection letter and decides whether to argue it, 9 hours a week.
Cara calls patients about unpaid balances, 20 a day, 6 minutes each."""},
    "wholesale": {"client": "a parts wholesaler (made up)", "notes": """\
Sales staff say order entry is the bottleneck.
Jo enters orders from email into the warehouse system, 120 a day, 4 minutes each.
Lee matches supplier bills to deliveries in a spreadsheet, 80 a week, 7 minutes each.
Lee pays matched supplier bills on Thursdays, 60 a week, 2 minutes each.
Sam answers stock questions on the phone, 30 a day.
Sam negotiates late delivery credits, 6 a month, 45 minutes each."""},
}
