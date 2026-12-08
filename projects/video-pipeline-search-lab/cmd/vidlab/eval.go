package main

import (
	"fmt"
	"os"

	"vidlab/internal/answer"
	"vidlab/internal/pipeline"
	"vidlab/internal/search"
)

func runEval() {
	rows := search.Eval()
	fmt.Println("retrieval (24 hand-labelled questions, hash embeddings, offline):")
	fmt.Printf("%-14s %6s %9s %6s\n", "mode", "MRR", "recall@3", "top1")
	for _, r := range rows {
		fmt.Printf("%-14s %6.3f %9.3f %6.3f\n", r.Mode, r.MRR, r.Recall3, r.Top1)
	}
	ab := answer.Abstention()
	fmt.Printf("\nabstention: %d of %d in-scope questions wrongly refused, %d of %d out-of-scope questions refused\n", ab.FalseAbstain, ab.InScope, ab.CorrectAbstain, ab.OutOfScope)
	c, w := pipeline.Run(pipeline.DefaultConfig(), pipeline.Checkpoint), pipeline.Run(pipeline.DefaultConfig(), pipeline.WholeAsset)
	fmt.Printf("\npipeline, same faults: wasted compute %.1f%% (checkpoint) vs %.1f%% (whole-asset); duplicate index docs %d vs %d\n",
		c.WastedPct, w.WastedPct, c.DupIndexDocs, w.DupIndexDocs)
	fail := false
	if err := search.Gate(rows); err != nil {
		fmt.Println("FAIL:", err)
		fail = true
	}
	if !(c.WastedCost < w.WastedCost && c.DupIndexDocs == 0 && len(c.DeadLettered) == 1) {
		fmt.Println("FAIL: checkpointed recovery regressed")
		fail = true
	}
	if ab.FalseAbstain > 3 || ab.CorrectAbstain < 6 {
		fmt.Println("FAIL: abstention regressed")
		fail = true
	}
	if fail {
		os.Exit(1)
	}
	fmt.Println("gates pass")
}
