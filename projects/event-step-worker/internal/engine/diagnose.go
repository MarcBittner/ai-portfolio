package engine

import (
	"fmt"
	"strings"
)

// Verdicts are the only answers a diagnosis may give.
var Verdicts = []string{"healthy", "transient-retry", "worker-crash", "permanent-error", "retries-exhausted", "in-progress"}

type Finding struct {
	Verdict string `json:"verdict"`
	Why     string `json:"why"`
	Cites   []int  `json:"cites"`
}

// Diagnose reads the journal and names what happened, citing journal lines.
func Diagnose(r Run) Finding {
	var lost, failed, failure []int
	exhausted, fatal := false, false
	for _, e := range r.Journal {
		switch e.Type {
		case "worker_lost", "crash_injected":
			lost = append(lost, e.Seq)
		case "step_failed":
			failed = append(failed, e.Seq)
		case "run_failed":
			failure = []int{e.Seq}
			fatal = e.Note == "non-retryable error"
			exhausted = !fatal
		}
	}
	switch {
	case fatal:
		return Finding{"permanent-error", "a step raised an error marked non-retryable, so the run stopped without retrying", append(failed, failure...)}
	case exhausted:
		return Finding{"retries-exhausted", fmt.Sprintf("the same step failed %d times and used every attempt", len(failed)), append(failed, failure...)}
	case r.Status != "completed":
		return Finding{"in-progress", "the run has not finished", nil}
	case len(lost) > 0:
		return Finding{"worker-crash", "the worker died mid-run; another one replayed the journal and finished", lost}
	case len(failed) > 0:
		return Finding{"transient-retry", "a step failed temporarily and succeeded on a later attempt", failed}
	}
	return Finding{"healthy", "every step succeeded on its first attempt", nil}
}

// Brief renders the journal for a model, without step payloads.
func Brief(r Run) string {
	var b strings.Builder
	for _, e := range r.Journal {
		note := e.Note
		// Ids and pids are dropped so the same failure gives the same prompt, which the gateway caches.
		switch e.Type {
		case "effect_applied", "effect_deduplicated", "worker_lost":
			note = ""
		}
		fmt.Fprintf(&b, "%d %s %s %s\n", e.Seq, e.Type, e.Step, note)
	}
	return b.String()
}
