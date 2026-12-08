from __future__ import annotations

SKILLS = {
    "distribution": "multiplying a number into a bracket",
    "like_terms": "combining like terms",
    "inverse_ops": "moving terms across the equals sign",
    "division": "dividing both sides",
    "balance": "doing the same thing to both sides",
    "arithmetic": "arithmetic",
}

PROBLEMS = [
    {"id": "p1", "text": "3(x - 2) + 4 = 2x + 9", "skills": ["distribution", "like_terms", "inverse_ops"],
     "samples": [
         {"label": "Slip: 3 times the bracket, second term forgotten", "steps": ["3x - 2 + 4 = 2x + 9", "3x + 2 = 2x + 9", "x = 7"]},
         {"label": "Correct worked solution", "steps": ["3x - 6 + 4 = 2x + 9", "3x - 2 = 2x + 9", "x - 2 = 9", "x = 11"]}]},
    {"id": "p2", "text": "5x - 7 = 2x + 8", "skills": ["inverse_ops", "division"],
     "samples": [
         {"label": "Slip: moved 2x across without changing its sign", "steps": ["7x - 7 = 8", "7x = 15", "x = 15/7"]},
         {"label": "Correct worked solution", "steps": ["3x - 7 = 8", "3x = 15", "x = 5"]}]},
    {"id": "p3", "text": "4(2x + 1) - 3x = 2(x + 5) + 6", "skills": ["distribution", "like_terms", "inverse_ops"],
     "samples": [
         {"label": "Slip: 8x - 3x written as 11x", "steps": ["8x + 4 - 3x = 2x + 10 + 6", "11x + 4 = 2x + 16", "9x = 12", "x = 4/3"]},
         {"label": "Correct worked solution", "steps": ["8x + 4 - 3x = 2x + 10 + 6", "5x + 4 = 2x + 16", "3x = 12", "x = 4"]}]},
    {"id": "p4", "text": "x/3 + 2 = 5", "skills": ["inverse_ops", "division"],
     "samples": [
         {"label": "Slip: moved +2 across without changing its sign", "steps": ["x/3 = 5 + 2", "x/3 = 7", "x = 21"]},
         {"label": "Correct worked solution", "steps": ["x/3 = 3", "x = 9"]}]},
    {"id": "p5", "text": "2(3x - 1) = 4(x + 2) - 2", "skills": ["distribution", "division"],
     "samples": [
         {"label": "Slip: divided one side by 2 and left the other", "steps": ["6x - 2 = 4x + 8 - 2", "6x - 2 = 4x + 6", "2x = 8", "x = 8"]},
         {"label": "Correct worked solution", "steps": ["6x - 2 = 4x + 8 - 2", "6x - 2 = 4x + 6", "2x = 8", "x = 4"]}]},
    {"id": "p6", "text": "7 - 2(x + 1) = 3x - 5", "skills": ["distribution", "like_terms", "inverse_ops", "division"],
     "samples": [
         {"label": "Slip: -2 times the bracket, second term forgotten", "steps": ["7 - 2x - 1 = 3x - 5", "6 - 2x = 3x - 5", "11 = 5x", "x = 11/5"]},
         {"label": "Correct worked solution", "steps": ["7 - 2x - 2 = 3x - 5", "5 - 2x = 3x - 5", "10 = 5x", "x = 2"]}]},
]
BY_ID = {p["id"]: p for p in PROBLEMS}
