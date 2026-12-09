package main

import (
	"context"
	"errors"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"time"

	"eventstep/internal/engine"
	"eventstep/internal/llm"
)

type Investigation struct {
	Code     engine.Finding `json:"code"`
	Model    string         `json:"model_text,omitempty"`
	Source   string         `json:"model_source"`
	Verdict  string         `json:"model_verdict,omitempty"`
	Cites    []int          `json:"model_cites,omitempty"`
	Invented []int          `json:"invented_cites,omitempty"`
	Check    string         `json:"check"` // agrees | rejected | unavailable
}

const system = `Name what happened to a job from its log. Pick exactly one:
healthy = run_completed and nothing else
transient-retry = step_failed, then run_completed
worker-crash = worker_lost, then run_completed
permanent-error = run_failed: non-retryable error
retries-exhausted = run_failed: attempts exhausted
Line 1: the name only. Line 2: one short sentence citing log lines as #number.`

var lineRef = regexp.MustCompile(`#\s*(\d+)`)

// CheckAnswer accepts a model diagnosis only if its verdict matches the code's
// and every journal line it cites exists in this run.
func CheckAnswer(r engine.Run, code engine.Finding, reply string) Investigation {
	in := Investigation{Code: code, Model: reply, Check: "rejected"}
	low := strings.ToLower(reply)
	first := len(low)
	for _, v := range engine.Verdicts {
		if i := strings.Index(low, v); i >= 0 && i < first {
			first, in.Verdict = i, v
		}
	}
	for _, m := range lineRef.FindAllStringSubmatch(reply, -1) {
		n, _ := strconv.Atoi(m[1])
		if slices.ContainsFunc(r.Journal, func(e engine.Entry) bool { return e.Seq == n }) {
			in.Cites = append(in.Cites, n)
		} else {
			in.Invented = append(in.Invented, n)
		}
	}
	if in.Verdict == code.Verdict && len(in.Invented) == 0 {
		in.Check = "agrees"
	}
	return in
}

func investigate(ctx context.Context, chat llm.Chatter, visitor string, r engine.Run) Investigation {
	code := engine.Diagnose(r)
	none := Investigation{Code: code, Check: "unavailable", Source: "no model configured"}
	if chat == nil {
		return none
	}
	ctx, cancel := context.WithTimeout(ctx, 60*time.Second)
	defer cancel()
	reply, err := chat.Chat(ctx, system, engine.Brief(r), visitor, 80)
	if err != nil {
		none.Source = "model unreachable or too slow"
		if errors.Is(err, llm.ErrBusy) {
			none.Source = "model gateway is busy, try again shortly"
		}
		return none
	}
	if reply.Tier == "offline" {
		none.Source = reply.Label
		return none
	}
	in := CheckAnswer(r, code, reply.Text)
	in.Source = reply.Label
	if in.Source == "" {
		in.Source = "gateway tier: " + reply.Tier
	}
	return in
}
