// Workflow step "Case filed": choose the docket and the arraignment date.
def days = inCustody ? custodyDays : releasedDays
def date = filed.plusDays(days)
while (date.dayOfWeek.value > 5) {
    date = date.plusDays(1)
}

def docket = 'General'
if (chargeCode == 'DUI') docket = 'DUI'
else if (chargeCode in ['SPD', 'SPD-OLD', 'PARK', 'NOINS']) docket = 'Traffic'

[docket: docket, arraignment: date, judgeReview: inCustody || docket == 'DUI']
