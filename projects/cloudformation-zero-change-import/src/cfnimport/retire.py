"""When is it safe to remove the old CloudFormation stack?"""

from __future__ import annotations


def check(plan: dict, imported: bool, retain: bool) -> dict:
    exposed = [r for r in plan["resources"] if not (retain or r["retain"]) and not r["address"].startswith("aws_s3_bucket_versioning.")]
    steps = [
        {"step": "Terraform has imported every supported resource with zero changes", "done": imported},
        {"step": "The stack has been updated with DeletionPolicy: Retain on every imported resource", "done": not exposed},
    ]
    if not imported:
        return {"allowed": False, "steps": steps, "message": "Refused: Terraform does not own these resources yet. Import first."}
    if exposed:
        names = ", ".join(r["logical_id"] + (" (holds data)" if r["holds_data"] else "") for r in exposed)
        return {"allowed": False, "steps": steps, "message": f"Refused: removing the stack now would make CloudFormation delete {names}."}
    if plan["unsupported"]:
        left = ", ".join(u["logical_id"] for u in plan["unsupported"])
        return {"allowed": True, "steps": steps, "message": f"Remove the imported resources from the stack, but keep the stack: {left} still lives there."}
    return {"allowed": True, "steps": steps, "message": "Safe to delete the stack. CloudFormation will let go of the resources and leave them running."}
