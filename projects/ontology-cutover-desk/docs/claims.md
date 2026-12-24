# Claims

- "The model cannot apply a change." | src/cutover/api.py:approve | POST /api/agent leaves state unchanged; only /api/approve calls ontology.apply
