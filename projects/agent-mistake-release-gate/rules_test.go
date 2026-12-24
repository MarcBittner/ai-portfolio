package main

import (
	"context"
	"errors"
	"strings"
	"testing"
)

func caseFor(t *testing.T, r FailedRun) Case {
	t.Helper()
	d, err := draftCase(context.Background(), nil, firstRelease(), r, r.Note, "")
	if err != nil {
		t.Fatalf("%s: %v", r.ID, err)
	}
	return Case{r.ID, r.Tab, r.Ticket, d.Expect}
}

func runByID(t *testing.T, id string) FailedRun {
	t.Helper()
	for _, r := range failedRuns() {
		if r.ID == id {
			return r
		}
	}
	t.Fatalf("no run %s", id)
	return FailedRun{}
}

func TestBaseCasesPassOnTheFirstRelease(t *testing.T) {
	for _, c := range baseCases() {
		got := runAgent(firstRelease(), c.Ticket)
		if got.Outcome != c.Expect.Outcome || got.Runbook != c.Expect.Runbook || got.Lookup.Status != c.Expect.Status {
			t.Errorf("%s %s: got %+v, want %+v", c.ID, c.Title, got, c.Expect)
		}
	}
}

func TestEachFailureIsPlacedOnTheStepThatBroke(t *testing.T) {
	want := map[string][2]string{
		"send-again":       {"Look up the transaction", "Backend service"},
		"wrong-network":    {"Read the ticket", "Model reading"},
		"old-runbook":      {"Find the runbook", "Search"},
		"no-runbook":       {"Find the runbook", "Missing knowledge"},
		"split-credit":     {"Apply the rules", "Business rule"},
		"one-confirmation": {"Look up the transaction", "Tool answer"},
	}
	for _, r := range failedRuns() {
		d := diagnose(firstRelease(), caseFor(t, r))
		var broke []string
		for _, s := range d.Steps {
			if s.Verdict == "broke here" {
				broke = append(broke, s.Step)
			}
		}
		if len(broke) != 1 || broke[0] != want[r.ID][0] || d.Cause != want[r.ID][1] || !d.Proven {
			t.Errorf("%s: broke %v, cause %q, proven %v", r.ID, broke, d.Cause, d.Proven)
		}
	}
}

func TestAStepFedAWrongInputIsNotBlamed(t *testing.T) {
	d := diagnose(firstRelease(), caseFor(t, runByID(t, "wrong-network")))
	if len(d.Steps) != 4 {
		t.Fatalf("steps: %+v", d.Steps)
	}
	if v := d.Steps[2].Verdict; v != "passed the mistake on" {
		t.Errorf("the lookup got the wrong network, verdict %q", v)
	}
}

func TestTwoBrokenStepsAreBothNamed(t *testing.T) {
	r := runByID(t, "wrong-network")
	c := caseFor(t, r)
	s := firstRelease()
	s.MatchBar = 99
	d := diagnose(s, c)
	if d.Cause != "Model reading and Search" || !d.Proven {
		t.Errorf("cause %q proven %v", d.Cause, d.Proven)
	}
}

func TestQuickFixIsBlockedAndCarefulFixPassesInAnyOrder(t *testing.T) {
	runs := failedRuns()
	fresh := make([]Case, len(runs))
	for i, r := range runs {
		fresh[i] = caseFor(t, r)
	}
	for mask := 0; mask < 1<<len(runs); mask++ {
		live, cases := firstRelease(), baseCases()
		for i, r := range runs {
			if mask&(1<<i) != 0 {
				r.Fixes[1].apply(&live)
				cases = append(cases, fresh[i])
			}
		}
		for i, r := range runs {
			if mask&(1<<i) != 0 {
				continue
			}
			all := append(append([]Case{}, cases...), fresh[i])
			quick, careful := live, live
			r.Fixes[0].apply(&quick)
			r.Fixes[1].apply(&careful)
			if g := gate(live, quick, all, r.ID); g.Pass || len(g.Reasons) == 0 {
				t.Errorf("mask %b: quick fix for %s got through", mask, r.ID)
			}
			if g := gate(live, careful, all, r.ID); !g.Pass {
				t.Errorf("mask %b: careful fix for %s blocked: %v", mask, r.ID, g.Reasons)
			}
		}
	}
}

func TestGateNamesMoneyPaidWithoutApproval(t *testing.T) {
	r := runByID(t, "split-credit")
	live := firstRelease()
	next := live
	r.Fixes[0].apply(&next)
	g := gate(live, next, append(baseCases(), caseFor(t, r)), r.ID)
	if !strings.Contains(strings.Join(g.Reasons, "|"), "pays 80 USD without approval") {
		t.Errorf("reasons %v", g.Reasons)
	}
}

func TestExplorerThatNeverAnswersGoesToAPerson(t *testing.T) {
	transactions["0xdeadbeef"] = Tx{Network: netEthereum, Timeouts: 99}
	defer delete(transactions, "0xdeadbeef")
	s := firstRelease()
	s.Timeout = "retry"
	r := runAgent(s, Ticket{Text: "My transfer of 1 ETH has not arrived, hash 0xdeadbeef."})
	if r.Outcome.Action != actHandOff || r.Lookup.Calls != 3 {
		t.Errorf("%+v", r)
	}
}

type fakeModel struct {
	text string
	err  error
}

func (f fakeModel) Ask(context.Context, string, string, string) (string, string, error) {
	return f.text, "test model", f.err
}

const goodDraft = `{"network":"Ethereum","runbook":"transfer-status","status":"pending","action":"wait","approval":false,"quote":"told them to wait"}`

func TestModelDraftIsUsedOnlyWhenCodeCanConfirmIt(t *testing.T) {
	r := runByID(t, "send-again")
	d, err := draftCase(context.Background(), fakeModel{text: "```json\n" + goodDraft + "\n```"}, firstRelease(), r, r.Note, "")
	if err != nil || d.Source != "test model" || d.Dropped != "" || d.Expect.Outcome.Action != actWait {
		t.Fatalf("%+v %v", d, err)
	}
	bad := map[string]string{
		"status the explorer denies": strings.Replace(strings.Replace(goodDraft, `"pending"`, `"confirmed"`, 1), `"wait"`, `"arrived"`, 1),
		"action against the rules":   strings.Replace(goodDraft, `"wait"`, `"arrived"`, 1),
		"invented quote":             strings.Replace(goodDraft, "told them to wait", "please wait a day", 1),
		"unknown runbook":            strings.Replace(goodDraft, "transfer-status", "made-up", 1),
		"wrong network":              strings.Replace(goodDraft, "Ethereum", "Tron", 1),
		"not JSON":                   "wait",
	}
	for name, text := range bad {
		d, err := draftCase(context.Background(), fakeModel{text: text}, firstRelease(), r, r.Note, "")
		if err != nil || d.Source != ruleSource || d.Dropped == "" || d.Expect.Status != stPending {
			t.Errorf("%s: %+v %v", name, d, err)
		}
	}
	d, err = draftCase(context.Background(), fakeModel{err: errors.New("model gateway timed out")}, firstRelease(), r, r.Note, "")
	if err != nil || d.Source != ruleSource || d.Dropped != "model gateway timed out" {
		t.Errorf("model down: %+v %v", d, err)
	}
}

func TestNoteThatCannotBecomeACaseIsRefused(t *testing.T) {
	r := runByID(t, "send-again")
	for _, note := range []string{"Bad answer.", "It is confirmed. The agent should have said it arrived."} {
		if _, err := draftCase(context.Background(), nil, firstRelease(), r, note, ""); err == nil {
			t.Errorf("accepted %q", note)
		}
	}
}

func TestCaseThatTheLiveVersionAlreadyPassesIsRefused(t *testing.T) {
	r := runByID(t, "send-again")
	live := firstRelease()
	r.Fixes[1].apply(&live)
	_, err := draftCase(context.Background(), nil, live, r, r.Note, "")
	if !errors.Is(err, errAlreadyRight) {
		t.Errorf("got %v", err)
	}
}

func TestWrongModelDraftThatAgreesWithItselfIsNotUsed(t *testing.T) {
	for name, c := range map[string]struct{ run, text string }{
		"other network, so nothing found": {"send-again", `{"network":"Tron","runbook":"transfer-status","status":"not found","action":"send_again","quote":"told them to wait"}`},
		"repeats the agent's own network": {"wrong-network", `{"network":"Ethereum","runbook":"transfer-status","status":"not found","action":"send_again","quote":"it arrived"}`},
		"runbook for another topic":       {"send-again", `{"network":"Ethereum","runbook":"unstaking-wait","status":"pending","action":"wait","quote":"told them to wait"}`},
		"other topic without a hash":      {"old-runbook", `{"network":"","runbook":"fee-credit","status":"no hash given","action":"ask_hash","quote":"revoke the approval"}`},
		"runbook we do have":              {"no-runbook", `{"network":"Cosmos Hub","runbook":"transfer-status","status":"confirmed","action":"arrived","quote":"is confirmed"}`},
	} {
		r := runByID(t, c.run)
		d, err := draftCase(context.Background(), fakeModel{text: c.text}, firstRelease(), r, r.Note, "")
		if err != nil || d.Source != ruleSource || d.Dropped == "" || d.Expect != caseFor(t, r).Expect {
			t.Errorf("%s: %+v %v", name, d, err)
		}
	}
}
