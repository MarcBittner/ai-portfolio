# Claims behind computed numbers in the README

- "replays 2,000 futures" | src/plandesk/delivery.py:8 | RUNS constant, pytest tests/test_core.py
- "the week by which 85 percent finish" | src/plandesk/delivery.py:9 | CONFIDENCE constant
- "a fixed list of 37 invented changes" | src/plandesk/delivery.py:31 | len(delivery.CHANGES) printed 37
- "three health plans plus one that is added by configuration, and 18 member cases" | src/plandesk/agent.py:7 | len(agent.CASES) printed 18
