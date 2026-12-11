from . import advise, data, sim


def main() -> None:
    env = data.seed_env()
    print(f"{env['name']}: {sim.metrics(env)}")
    for f in advise.findings(env):
        print(f"\n[{'BLOCKED' if f['blast']['blocked'] else 'ok'}] {f['title']}\n  {f['rationale']}")
        for c in f["blast"]["checks"]:
            print(f"    {'pass' if c['ok'] else 'FAIL'} {c['rule']}: {c['detail']}")
        if f.get("alternative"):
            print(f"  -> {f['alternative']['label']}")


if __name__ == "__main__":
    main()
