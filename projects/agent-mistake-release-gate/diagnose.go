package main

import "strings"

const (
	verdictFine   = "fine"
	verdictBroke  = "broke here"
	verdictPassed = "passed the mistake on"
)

var stepNames = [4]string{"Read the ticket", "Find the runbook", "Look up the transaction", "Apply the rules"}

type StepReport struct {
	Step     string `json:"step"`
	Did      string `json:"did"`
	Right    string `json:"right"`
	Isolated string `json:"isolated"`
	Verdict  string `json:"verdict"`
}

type Diagnosis struct {
	Steps    []StepReport `json:"steps"`
	Cause    string       `json:"cause"`
	Why      string       `json:"why"`
	Repaired string       `json:"repaired"`
	Proven   bool         `json:"proven"`
}

func runbookTitle(id string) string {
	for _, b := range runbooks {
		if b.ID == id {
			return b.Title
		}
	}
	return "none"
}

func readingText(r Reading) string {
	parts := []string{}
	if r.Network != "" {
		parts = append(parts, r.Network)
	}
	if r.Hash != "" {
		return strings.Join(append(parts, r.Hash), ", ")
	}
	return strings.Join(append(parts, stNoHash), ", ")
}

func lookupText(l Lookup) string {
	if l.Note == "" {
		return l.Status
	}
	return l.Status + " (" + l.Note + ")"
}

func trace(r Run) [4]string {
	return [4]string{readingText(r.Reading), runbookTitle(r.Runbook), lookupText(r.Lookup), r.Outcome.String()}
}

func inLibrary(s Settings, id string) bool {
	for _, b := range library(s) {
		if b.ID == id {
			return true
		}
	}
	return false
}

// diagnose runs every step again on its own with the right input. Only a step that is still wrong
// then is at fault; a step that comes right was handed somebody else's mistake.
func diagnose(s Settings, c Case) Diagnosis {
	run, want := runAgent(s, c.Ticket), c.Expect
	rightReading := run.Reading
	if want.Network != "" {
		rightReading.Network = want.Network
	}
	alone := Run{
		Reading: run.Reading,
		Runbook: run.Runbook,
		Lookup:  lookUp(s, rightReading.Network, rightReading.Hash),
		Outcome: decide(s.Credit, want.Runbook, want.Status, rightReading.Amount, c.Ticket.PaidToday),
	}
	inRun := [4]bool{run.Reading == rightReading, run.Runbook == want.Runbook, run.Lookup.Status == want.Status, run.Outcome == want.Outcome}
	onItsOwn := [4]bool{inRun[0], inRun[1], alone.Lookup.Status == want.Status, alone.Outcome == want.Outcome}
	did, isolated := trace(run), trace(alone)
	right := [4]string{readingText(rightReading), runbookTitle(want.Runbook), want.Status, want.Outcome.String()}

	d := Diagnosis{}
	var causes, whys []string
	for i, name := range stepNames {
		verdict := verdictFine
		switch {
		case !onItsOwn[i]:
			verdict = verdictBroke
			cause, why := causeOf(i, s, want, alone.Lookup)
			causes, whys = append(causes, cause), append(whys, why)
		case !inRun[i]:
			verdict = verdictPassed
		}
		d.Steps = append(d.Steps, StepReport{name, did[i], right[i], isolated[i], verdict})
	}
	d.Cause, d.Why = strings.Join(causes, " and "), strings.Join(whys, " ")

	reading, runbook := run.Reading, run.Runbook
	if !onItsOwn[0] {
		reading = rightReading
	}
	if !onItsOwn[1] {
		runbook = want.Runbook
	}
	status := lookUp(s, reading.Network, reading.Hash).Status
	if !onItsOwn[2] {
		status = want.Status
	}
	repaired := decide(s.Credit, runbook, status, reading.Amount, c.Ticket.PaidToday)
	if !onItsOwn[3] {
		repaired = want.Outcome
	}
	d.Repaired = repaired.String()
	d.Proven = len(causes) > 0 && repaired == want.Outcome
	return d
}

func causeOf(step int, s Settings, want Expect, l Lookup) (cause, why string) {
	switch step {
	case 0:
		return "Model reading", "The ticket names the network. The agent read a different one."
	case 1:
		if !inLibrary(s, want.Runbook) {
			return "Missing knowledge", "The runbook this ticket needs is not in the library, so search returned the nearest one."
		}
		return "Search", "The right runbook is in the library. Search did not return it."
	case 2:
		if strings.Contains(l.Note, "timed out") {
			return "Backend service", "The explorer timed out and the agent took that for an answer."
		}
		return "Tool answer", "The explorer answered. The agent read the confirmations wrongly."
	}
	return "Business rule", "Every input was right. The rule itself let the wrong action through."
}
