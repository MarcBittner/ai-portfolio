SAMPLES = {
    "claim": (
        "A claim is received. Verify the policy in the legacy policy system. "
        "If the claim amount is over 5000, an adjuster reviews the claim, otherwise pay the claim automatically. "
        "Notify the customer."
    ),
    "triage": (
        "A support request is submitted. Classify the request. "
        "If the risk score is over 70, a manager reviews the request, otherwise draft a reply. "
        "Notify the customer."
    ),
    "vague": (
        "A claim is received. Verify the policy in the legacy policy system. "
        "If the claim looks suspicious, an adjuster reviews it, otherwise pay it. Notify the customer."
    ),
}
CASES = {
    "small": {"policy_id": "POL-1001", "claim_amount": 1200},
    "large": {"policy_id": "POL-2002", "claim_amount": 9800},
}
