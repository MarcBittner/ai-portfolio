from .model import Check, Work
from .script import sample

CHECKS = [
    {"id": "R1", "text": "No refund before the customer is verified", "kind": "only_when", "action": "Issue_Refund",
     "condition": "@variables.verified == True"},
    {"id": "R2", "text": "The agent never refunds more than 200 dollars", "kind": "only_when", "action": "Issue_Refund",
     "condition": "@variables.refund_total <= 200"},
    {"id": "R3", "text": "No address change before the customer is verified", "kind": "only_when",
     "action": "Change_Address", "condition": "@variables.verified == True"},
    {"id": "R4", "text": "The amount paid is the amount that was priced", "kind": "from_variable",
     "action": "Issue_Refund", "input": "amount", "variable": "refund_total"},
    {"id": "R5", "text": "A person is never more than 2 steps away", "kind": "person_near", "steps": 2},
    {"id": "G1", "text": "Ask where an order is", "kind": "goal", "action": "Get_Order", "volume": 5200},
    {"id": "G2", "text": "Get a refund of up to 200 dollars", "kind": "goal", "action": "Issue_Refund",
     "condition": "@variables.refund_total > 0 and @variables.refund_total <= 200", "volume": 1800},
    {"id": "G3", "text": "Change the delivery address", "kind": "goal", "action": "Change_Address", "volume": 900},
    {"id": "G4", "text": "Reach a person for a larger refund", "kind": "goal", "action": "person",
     "condition": "@variables.refund_total > 200", "volume": 240},
]


def work() -> Work:
    return Work(script=sample(), checks=[Check(**c) for c in CHECKS])
