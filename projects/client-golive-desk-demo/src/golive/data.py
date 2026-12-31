"""One invented client: an insurer that receives claim notices in many shapes."""

FIELDS = [
    {"name": "claim_number", "type": "id", "required": True, "labels": ["Claim Number"]},
    {"name": "policy_number", "type": "id", "required": True, "labels": ["Policy Number"]},
    {"name": "claimant", "type": "text", "required": True, "labels": ["Claimant"]},
    {"name": "loss_date", "type": "date", "required": True, "labels": ["Date of Loss"]},
    {"name": "amount", "type": "money", "required": True, "labels": ["Amount Claimed"]},
    {"name": "adjuster", "type": "text", "required": False, "labels": ["Adjuster"]},
]

DOCS = [
    {
        "id": "web-form",
        "title": "Web form",
        "text": "FIRST NOTICE OF LOSS\nClaim Number: CL-20418\nPolicy Number: HO-77120\nClaimant: Dana Whitfield\n"
        "Date of Loss: 03/14/2026\nAmount Claimed: $4,210.00\nAdjuster: R. Osei\nWater came through the kitchen ceiling.",
        "expected": {"claim_number": "CL-20418", "policy_number": "HO-77120", "claimant": "Dana Whitfield",
                     "loss_date": "2026-03-14", "amount": "4210.00", "adjuster": "R. Osei"},
    },
    {
        "id": "broker-email",
        "title": "Broker email",
        "text": "Subject: new loss\n\nPlease open a file.\nClaim Ref: CL-20433\nPolicy No: AU-30981\nInsured: Miguel Arroyo\n"
        "Reported on: 04/02/2026\nLoss Date: March 29, 2026\nEstimate: $1,875.50\nRear bumper, parking lot.",
        "expected": {"claim_number": "CL-20433", "policy_number": "AU-30981", "claimant": "Miguel Arroyo",
                     "loss_date": "2026-03-29", "amount": "1875.50", "adjuster": ""},
    },
    {
        "id": "scanned-letter",
        "title": "Scanned letter",
        "text": "RE: hail damage\nClaim Ref: CL-20447\nPolicy No: HO-55204\nInsured: Priya Raman\nLoss Date: 2026-04-11\n"
        "Estimate: pending contractor visit\nAdjuster: T. Lindqvist",
        "expected": {"claim_number": "CL-20447", "policy_number": "HO-55204", "claimant": "Priya Raman",
                     "loss_date": "2026-04-11", "amount": "", "adjuster": "T. Lindqvist"},
    },
    {
        "id": "agent-portal",
        "title": "Agent portal export",
        "text": "Claim Number: CL-20460\nPolicy Number: CP-10877\nClaimant: Bluewater Bakery LLC\nDate of Loss: April 18, 2026\n"
        "Amount Claimed: USD 12,400\nHandler: J. Mbeki\nWalk-in cooler failed overnight.",
        "expected": {"claim_number": "CL-20460", "policy_number": "CP-10877", "claimant": "Bluewater Bakery LLC",
                     "loss_date": "2026-04-18", "amount": "12400.00", "adjuster": "J. Mbeki"},
    },
]

FIX_LABELS = {
    "claim_number": ["Claim Ref"],
    "policy_number": ["Policy No"],
    "claimant": ["Insured"],
    "loss_date": ["Loss Date"],
    "amount": ["Estimate"],
    "adjuster": ["Handler"],
}
