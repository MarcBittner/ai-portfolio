package sample

import (
	"context"
	"encoding/json"
	"fmt"
	"os"
	"strings"
	"testing"

	"billingrecovery/internal/recovery"
)

func rated(context.Context, []recovery.Invoice) (map[string]recovery.Rated, error) {
	raw, err := os.ReadFile("testdata/rated.json")
	if err != nil {
		return nil, err
	}
	var out map[string]recovery.Rated
	return out, json.Unmarshal(raw, &out)
}

func view(t *testing.T, ops []recovery.Op) recovery.View {
	t.Helper()
	d, err := recovery.Replay(context.Background(), ops, Files, rated)
	if err != nil {
		t.Fatal(err)
	}
	return d.View(recovery.Query{})
}

func groups(v recovery.View) string {
	var out []string
	for _, g := range v.Groups {
		out = append(out, fmt.Sprintf("%s=%d", g.Action, g.Count))
	}
	return strings.Join(out, " ")
}

// Counted by hand from the numbers at the top of script/sample.rb.
func TestSampleIncident(t *testing.T) {
	ops := []recovery.Op{{Type: "sample"}}
	v := view(t, ops)
	// refund 35 doubled + 1 support already returned + 7 credit ignored; paid 6+22+14 lost writes + 1 with nothing due;
	// retry 3+11+6; charge 43+2+1; wait 2+4+2+3+1; hold large, disputed, currency, false paid.
	if want := "refund=43 mark_paid=43 carry_forward=3 dunning=9 retry_same_key=20 charge=46 wait=12 hold=4 none=232"; groups(v) != want {
		t.Fatalf("got  %s\nwant %s", groups(v), want)
	}
	// On 2.15.0: 42 lost writes, 11 single calls that landed, 6 double calls, 4 paid with a second call open.
	// On 2.14.3 the 6 lost writes from before the deploy are recognised by their key.
	if v.Outcomes[1].Again != 63 || v.Outcomes[2].Again != 57 || v.Outcomes[3].Again != 0 {
		t.Fatalf("%+v", v.Outcomes)
	}

	ops = append(ops, recovery.Op{Type: "approve", Plan: v.PlanID}, recovery.Op{Type: "run", DieAt: 40})
	if v = view(t, ops); v.Phase != "crashed" || v.Steps != 164 {
		t.Fatal(v.Phase, v.Steps)
	}
	ops = append(ops, recovery.Op{Type: "resume"})
	v = view(t, ops)
	// Of the 20 repeated keys the 11 that landed come back; step 40 was the refund sent twice.
	if got := v.Last.Tally; got != (recovery.Tally{Done: 125, Skipped: 39, Resent: 1, Returned: 12, Refused: 1, Declined: 2}) {
		t.Fatalf("%+v", got)
	}
	if v.Phase != "waiting" {
		t.Fatal(v.Phase)
	}

	ops = append(ops, recovery.Op{Type: "export"})
	v = view(t, ops)
	// 3 second charges to return, 7 to mark paid, 2 that never landed.
	if want := "refund=3 mark_paid=7 carry_forward=0 dunning=0 retry_same_key=0 charge=2 wait=0 hold=4 none=396"; groups(v) != want {
		t.Fatalf("got  %s\nwant %s", groups(v), want)
	}
	ops = append(ops, recovery.Op{Type: "approve", Plan: v.PlanID}, recovery.Op{Type: "run"})
	v = view(t, ops)
	if v.Phase != "closed" || v.Outcomes[len(v.Outcomes)-1].Again != 0 {
		t.Fatalf("%s %+v", v.Phase, v.Outcomes)
	}
	// Still over: the large refund and the disputed charge. Still unpaid: the one marked paid by hand.
	if left := v.Outcomes[0]; left.Over != 2 || left.Unpaid != 1 {
		t.Fatalf("%+v", left)
	}
}

// With an export that runs ten hours late, the calls that never landed can only be settled ten hours
// after the last of them. One fresh export has to be enough.
func TestOneFreshExportIsEnoughWhenTheExportIsLate(t *testing.T) {
	ops := []recovery.Op{{Type: "sample"}}
	rules := view(t, ops).Settings
	rules.ExportLagMin = 600
	v := view(t, append(ops, recovery.Op{Type: "settings", Settings: &rules}, recovery.Op{Type: "export"}))
	for _, g := range v.Groups {
		if g.Action == recovery.Wait && g.Count != 0 {
			t.Fatalf("%d still wait at %s", g.Count, v.Through)
		}
	}
}

// One day later the 20 keys are forgotten. 3 calls are old enough for the export to prove they never
// landed, 11 + 6 are not.
func TestOneDayLaterTheOldKeysAreForgotten(t *testing.T) {
	ops := []recovery.Op{{Type: "sample"}}
	rules := view(t, ops).Settings
	rules.Now = rules.Now.AddDate(0, 0, 1)
	moved := map[string]int{}
	for _, c := range view(t, append(ops, recovery.Op{Type: "settings", Settings: &rules})).Changes {
		moved[c.From+" to "+c.To] = c.Count
	}
	if len(moved) != 2 || moved["retry_same_key to wait"] != 17 || moved["retry_same_key to charge"] != 3 {
		t.Fatal(moved)
	}
}
