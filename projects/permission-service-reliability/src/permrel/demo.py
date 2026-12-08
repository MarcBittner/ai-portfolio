from . import agent, telemetry

if __name__ == "__main__":
    for key, inc in telemetry.seeded().items():
        inv = agent.investigate(inc)
        print(f"{key:20} -> {inv['root_cause']} ({inv['verdict']}): {inv['conclusion'][:110]}")
