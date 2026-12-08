from ragbench.bench import DEFAULT_GRID as G
from ragbench.bench import expand_grid, sweep


def main() -> None:
    board = sweep(expand_grid(G["chunkers"], G["sizes"], G["overlaps"], G["embedders"],
                              G["retrievals"], G["rerankers"], G["k"]))
    print(f"{'#':>2} {'config':<42} {'hit@1':>6} {'MRR':>6} {'nDCG':>6} {'ctxP':>6}")
    for r in board[:10]:
        m = r["metrics"]
        print(f"{r['rank']:>2} {r['key']:<42} {m['hit_at_1']:>6.3f} {m['mrr']:>6.3f} "
              f"{m['ndcg_at_10']:>6.3f} {m['context_precision']:>6.3f}")


if __name__ == "__main__":
    main()
