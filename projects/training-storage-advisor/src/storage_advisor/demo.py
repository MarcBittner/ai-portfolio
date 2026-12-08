from . import advise, data, sim


def main() -> None:
    env = data.seed_env()
    s = sim.summary(env)
    print(f"{env['name']}: idle GPU ${s['idle_usd_day']:,.0f}/day, storage ${s['storage_usd_month']:,.0f}/month")
    for f in advise.findings(env):
        print(f"\n[{'BLOCKED' if f['blast']['blocked'] else 'ok'}] {f['title']}\n  {f['rationale']}")
        for c in f["blast"]["checks"]:
            print(f"    {'pass' if c['ok'] else 'FAIL'} {c['rule']}: {c['detail']}")
        if f.get("alternative"):
            print(f"  -> {f['alternative']['label']}")


if __name__ == "__main__":
    main()
