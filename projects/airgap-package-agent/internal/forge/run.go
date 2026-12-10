package forge

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"strings"
)

const MaxAttempts = 3

type Attempt struct {
	N       int               `json:"n"`
	Brain   string            `json:"brain"`
	Note    string            `json:"note,omitempty"`
	Plan    Plan              `json:"plan"`
	Files   map[string]string `json:"files"`
	Report  Report            `json:"report"`
	Refused []string          `json:"refused,omitempty"`
}

type Bundle struct {
	Name   string   `json:"name"`
	Digest string   `json:"digest"`
	Images []string `json:"images"`
	Files  []string `json:"files"`
}

type Run struct {
	ID       string    `json:"id"`
	Sample   string    `json:"sample"`
	Target   string    `json:"target"`
	Status   string    `json:"status"` // running | passed | failed | awaiting_approval
	Reason   string    `json:"reason,omitempty"`
	Attempts []Attempt `json:"attempts"`
	Egress   []string  `json:"awaiting,omitempty"`
	Approver string    `json:"approver,omitempty"`
	Bundle   *Bundle   `json:"bundle,omitempty"`
}

// Execute drafts, writes, validates and repairs. onStep sees the run after every attempt.
func Execute(ctx context.Context, run Run, s Sample, brain Brain, onStep func(Run)) Run {
	facts := ReadFacts(s)
	run.Status = "running"
	var last *Report
	for n := 1; n <= MaxAttempts; n++ {
		a := Attempt{N: n}
		plan, label, err := brain.Plan(ctx, s, facts, run.Target, n, last)
		if err != nil {
			a.Note = err.Error() + "; the scripted stand-in drafted this attempt instead"
			plan, label, _ = Scripted{}.Plan(ctx, s, facts, run.Target, n, last)
		}
		a.Plan, a.Brain = plan, label

		box, err := NewSandbox(s)
		if err != nil {
			run.Status, run.Reason = "failed", "could not create a sandbox"
			return run
		}
		for name, content := range plan.Writes {
			_ = box.Write(name, content)
		}
		for name, content := range Render(facts, plan) {
			_ = box.Write(name, content)
		}
		a.Files = box.Read("zarf.yaml", "uds-package.yaml")
		a.Refused = box.Refused
		a.Report = Validate(facts, a.Files, run.Target, box.Refused)
		box.Close()

		run.Attempts = append(run.Attempts, a)
		last = &a.Report
		if a.Report.Passed() {
			if len(a.Report.NeedsApproval) > 0 {
				run.Status, run.Egress = "awaiting_approval", a.Report.NeedsApproval
				run.Reason = "all checks pass, but the package opens a network path out: a person decides"
			} else {
				run.Status, run.Reason = "passed", "all checks pass"
				run.Bundle = Assemble(s, a.Files)
			}
			return run
		}
		if !a.Report.Fixable() {
			run.Status = "failed"
			run.Reason = "the app itself has to change: " + strings.Join(a.Report.Failed(), ", ")
			return run
		}
		onStep(run)
	}
	run.Status = "failed"
	run.Reason = fmt.Sprintf("still failing after %d attempts: %s", MaxAttempts, strings.Join(last.Failed(), ", "))
	return run
}

func Decide(run Run, s Sample, who string, approve bool) (Run, error) {
	if run.Status != "awaiting_approval" {
		return run, fmt.Errorf("run is %s, nothing to decide", run.Status)
	}
	who = strings.TrimSpace(who)
	if who == "" || len(who) > 60 {
		return run, fmt.Errorf("a name is required")
	}
	run.Approver = who
	if !approve {
		run.Status, run.Reason = "failed", who+" refused the network rule"
		return run, nil
	}
	run.Status, run.Reason = "passed", who+" approved egress to "+strings.Join(run.Egress, ", ")
	run.Bundle = Assemble(s, run.Attempts[len(run.Attempts)-1].Files)
	return run, nil
}

// Assemble lists what would ship and hashes it, so the same inputs always give the same digest.
func Assemble(s Sample, generated map[string]string) *Bundle {
	all := map[string]string{}
	for n, c := range s.Files {
		if strings.HasPrefix(n, "manifests/") {
			all[n] = c
		}
	}
	for n, c := range generated {
		all[n] = c
	}
	h := sha256.New()
	b := &Bundle{Name: s.ID + "-0.1.0"}
	for _, n := range sortedKeys(all) {
		fmt.Fprintf(h, "%s\x00%d\x00%s", n, len(all[n]), all[n])
		b.Files = append(b.Files, n)
	}
	for _, i := range ReadFacts(s).Images {
		p, _ := Pin(i)
		b.Images = append(b.Images, p)
	}
	b.Digest = "sha256:" + hex.EncodeToString(h.Sum(nil))
	return b
}
