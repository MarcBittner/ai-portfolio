package main

import (
	"fmt"
	"time"

	"durablefleet/internal/copilot"
	"durablefleet/internal/engine"
)

// runEval is the gate: the durable run must survive the scripted pod kill with no duplicates,
// the naive run must visibly fail, and the keyword baseline must get every guided alert right.
func runEval() int {
	cfg := engine.Config{StepDelay: time.Millisecond, DetectDelay: 20 * time.Millisecond,
		SLOLatency: 5 * time.Second, SLOTarget: 0.95}
	fails := 0
	check := func(name string, ok bool, detail string) {
		mark := "PASS"
		if !ok {
			mark, fails = "FAIL", fails+1
		}
		fmt.Printf("%s  %-52s %s\n", mark, name, detail)
	}
	run := func(m engine.Mode) engine.Summary {
		f := engine.NewFleet("eval", m, cfg)
		f.Start(true)
		f.Wait()
		return f.Snapshot().Summary
	}
	d := run(engine.Durable)
	check("durable: all 6 workflows complete after pod kill", d.Completed == 6, fmt.Sprintf("%d/6", d.Completed))
	check("durable: zero duplicate or leaked resources", d.DuplicateResources == 0 && d.LeakedResources == 0,
		fmt.Sprintf("dup=%d leaked=%d", d.DuplicateResources, d.LeakedResources))
	check("durable: the re-executed call was deduplicated", d.DedupedCalls == 1, fmt.Sprintf("%d", d.DedupedCalls))
	n := run(engine.Naive)
	check("naive: the kill causes a failed workflow", n.Failed == 1, fmt.Sprintf("failed=%d", n.Failed))
	check("naive: resources leak", n.LeakedResources > 0, fmt.Sprintf("leaked=%d", n.LeakedResources))
	check("naive: error budget burns faster than 1x", n.SLO.BurnRate > 1, fmt.Sprintf("%.2fx", n.SLO.BurnRate))
	for _, a := range copilot.Alerts {
		got := copilot.RuleChoice(a.Text)
		check("triage baseline "+a.ID, got == a.Expected, got)
	}
	if fails > 0 {
		fmt.Printf("%d check(s) failed\n", fails)
		return 1
	}
	fmt.Println("all checks passed")
	return 0
}
