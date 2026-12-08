from . import agent
from .telemetry import KEYS

for k in KEYS:
    r = agent.investigate(k)
    print(f"{k:20} -> {r['verdict']:11} {r['root_cause'] or '-':20} {r['conclusion'][:90]}")
