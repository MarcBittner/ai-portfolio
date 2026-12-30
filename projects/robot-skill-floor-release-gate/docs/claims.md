# Claims and where they are backed

- "tests the learned controller under five floor conditions" | src/skillgate/gate.py | tests/test_gate.py, the held and shipped paths
- "checks delay and power on the robot's computer" | src/skillgate/gate.py compute() | tests/test_gate.py, a late model is never shipped
- "Collecting teleoperation data for a failing condition trains it again and adds to the bill" | src/skillgate/gate.py | tests/test_gate.py, hold into ship
- "Nothing a visitor enters is stored." | src/skillgate/api.py | no database and no write anywhere
