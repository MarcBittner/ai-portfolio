from . import flow


def main() -> None:
    for cid in ("motor-vehicles", "licensing-board", "workforce-agency"):
        r = flow.run(cid)
        print(f"\n{r['customer']['name']}: {'READY' if r['ready'] else 'NOT READY'}")
        for c in r["causes"]:
            print(f"  [{c['rule']}] {c['cause']} -> {c['fix']}")
        if not r["ready"]:
            done = flow.converge(cid)
            print(f"  after {len(done['steps'])} fix round(s): {'READY' if done['ready'] else 'NOT READY'}")


if __name__ == "__main__":
    main()
