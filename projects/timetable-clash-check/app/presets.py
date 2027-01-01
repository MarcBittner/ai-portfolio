"""Three changes ready to press, for someone who does not know schools. tests/test_desk.py holds what each one does."""

PRESETS = [
    {"id": "good", "label": "Add a second Physics class in period 4", "change": {"type": "add", "class": "Physics A", "period": 4, "teacher": 13}},
    {"id": "harm", "label": "Move AP Calculus to period 6", "change": {"type": "move", "class": "AP Calculus A", "period": 6}},
    {"id": "refused", "label": "Move Orchestra to period 2", "change": {"type": "move", "class": "Orchestra A", "period": 2}},
]
