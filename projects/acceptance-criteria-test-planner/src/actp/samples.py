SAMPLES = [
    {"id": "billing", "title": "1. Billing retry and dunning release",
     "text": """Release: Billing retry and dunning release
Budget hours: 8
---
Story: Retry failed card payments
Impact: high
Risk: high
Scope: new
Criteria:
- A failed card charge is retried up to 3 times on days 1, 3 and 7
- A customer who updates the card from the dunning email is charged on the next retry
- Charges that succeed after a card update appear exactly once in the ledger
---
Story: Dunning email sequence
Impact: medium
Risk: low
Scope: change
Criteria:
- A customer receives the first dunning email the day after a failed charge
- Dunning emails stop when the charge succeeds or the customer unsubscribes
---
Story: Invoice PDF download
Impact: low
Risk: medium
Scope: change
Criteria:
- The customer can download the invoice PDF from the billing page
- The PDF shows the correct line items and total
---
Story: Admin refund tool
Impact: high
Risk: high
Scope: change
Criteria:
- An admin can refund a charge from the order page
- The refund should be fast and the page should feel easy to use
---
Story: Payment method cleanup job
Impact: low
Risk: low
Scope: fix
Criteria:
- Expired payment methods are removed after 90 days
---
Story: Refund audit log
Impact: low
Risk: low
Scope: fix
"""},
    {"id": "affiliate", "title": "2. Affiliate lead routing release",
     "text": """Release: Affiliate lead routing release
Budget hours: 10
---
Story: Duplicate lead detection
Impact: high
Risk: high
Scope: new
Criteria:
- A lead with the same email and offer within 24 hours is marked duplicate
- The original lead keeps the attribution
- A request missing the email is rejected with a 422
---
Story: Click redirect and tracking
Impact: high
Risk: medium
Scope: change
Criteria:
- A tracking link redirects to the merchant offer page within 300 milliseconds
- The click is recorded with affiliate id, sub id and timestamp
---
Story: Payout report export
Impact: medium
Risk: medium
Scope: new
Criteria:
- The payout report shows approved conversions for the selected date range
- The export should work correctly for large accounts
---
Story: Publisher onboarding checklist
Impact: low
Risk: low
Scope: change
Criteria:
- A new publisher sees the contract and tax steps before activation
---
Story: Fraud score threshold change
Impact: high
Risk: high
Scope: change
"""},
    {"id": "contact_center", "title": "3. Contact center IVR release",
     "text": """Release: Contact center IVR release
Budget hours: 7
---
Story: IVR menu routing
Impact: high
Risk: high
Scope: new
Criteria:
- Pressing 1 routes the caller to the billing queue
- Pressing 2 routes the caller to the support queue
- An invalid extension replays the menu and offers an operator after two failed attempts
---
Story: Call recording consent
Impact: high
Risk: high
Scope: new
Criteria:
- A recorded call plays a consent message before recording starts
---
Story: Callback scheduling
Impact: medium
Risk: medium
Scope: change
Criteria:
- A caller can request a callback and keeps their place in the queue
- The callback should be quick and easy
---
Story: Agent warm transfer
Impact: medium
Risk: high
Scope: new
Criteria:
- An agent can transfer a call to another agent with context
- The caller is not disconnected during the transfer
---
Story: After-hours voicemail
Impact: low
Risk: low
Scope: fix
"""},
]
