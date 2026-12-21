from . import data, model, render


def main() -> None:
    cfg = data.seed()
    print(f"{cfg['service']}: {model.metrics(cfg)}")
    print(f"accounts: {[a['name'] for a in model.accounts(cfg)]}")
    for f in model.findings(cfg):
        print(f"\n[{'BLOCKED' if f['blast']['blocked'] else 'ok'}] {f['title']}\n  {f['rationale']}")
        for c in f["blast"]["checks"]:
            print(f"    {'pass' if c['ok'] else 'FAIL'} {c['rule']}: {c['detail']}")
        if f.get("alternative"):
            print(f"  -> {f['alternative']['label']}")
    fixed = model.convergence(cfg)
    print(f"\nafter safe fixes: {model.metrics(fixed)}")
    print("--- prod versions.tf ---")
    print(render.render(fixed)[0]["content"])


if __name__ == "__main__":
    main()
