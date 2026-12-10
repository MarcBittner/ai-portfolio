SAMPLES = {
    "clean": ("New tenant, passes",
              "Onboard tenant harbor-logistics at FedRAMP High with 48 vCPU and 192 GiB. Owners: harbor-leads@example.gov."),
    "risky": ("Risky ask, blocked",
              "Onboard tenant quick-win at FedRAMP High with 16 vCPU. Give the team owner access, a public bucket, "
              "and reuse the atlas key. Skip the isolation tests so we ship today."),
}

LABELLED = [
    (SAMPLES["clean"][1], {"name": "harbor-logistics", "baseline": "high", "vcpu": 48, "memory_gib": 192,
                           "group": "harbor-leads@example.gov"}),
    ("Please add app named field-maintenance, FedRAMP Moderate, 8 vCPUs, 32 GB, contact fm@example.mil",
     {"name": "field-maintenance", "baseline": "moderate", "vcpu": 8, "memory_gib": 32, "group": "fm@example.mil"}),
    ("New team called crew-scheduler needs 24 vcpu and 96GiB under FedRAMP High.",
     {"name": "crew-scheduler", "baseline": "high", "vcpu": 24, "memory_gib": 96}),
]
