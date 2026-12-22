package sync

import (
	"slices"
	"testing"
)

func all(worker, audience, dest string) Options {
	return Options{Audience: audience, Destination: dest, Worker: worker, Timeout: true, Crash: true, OptOut: true, RuleChange: true}
}

func must(t *testing.T, o Options) Result {
	t.Helper()
	res, err := Start(Contacts(), o)
	if err != nil {
		t.Fatal(err)
	}
	return res
}

func TestReviewedPassesEveryCheckEverywhere(t *testing.T) {
	for _, a := range Audiences {
		for _, d := range Destinations {
			res := must(t, all("reviewed", a.ID, d.ID))
			for _, c := range res.Checks {
				if !c.Pass {
					t.Errorf("%s/%s: %s: %s", a.ID, d.ID, c.Name, c.Says)
				}
			}
			if res.Holds != res.Desired {
				t.Errorf("%s/%s holds %d, wants %d", a.ID, d.ID, res.Holds, res.Desired)
			}
		}
	}
}

func TestDraftFailsEveryCheckEverywhere(t *testing.T) {
	for _, a := range Audiences {
		for _, d := range Destinations {
			for _, c := range must(t, all("draft", a.ID, d.ID)).Checks {
				if c.Pass {
					t.Errorf("%s/%s: %s passed for the draft worker", a.ID, d.ID, c.Name)
				}
			}
		}
	}
}

func TestEachFaultBreaksOnlyItsCheck(t *testing.T) {
	cases := []struct {
		name string
		set  func(*Options)
		fail []string
	}{
		{"none", func(*Options) {}, nil},
		{"timeout", func(o *Options) { o.Timeout = true }, []string{"idempotency"}},
		{"crash", func(o *Options) { o.Crash = true }, []string{"correctness"}},
		{"optout", func(o *Options) { o.OptOut = true }, []string{"privacy"}},
		{"rule change", func(o *Options) { o.RuleChange = true }, []string{"concurrency", "idempotency"}},
	}
	for _, tc := range cases {
		o := Options{Audience: "recent-buyers", Destination: "social", Worker: "draft"}
		tc.set(&o)
		for _, c := range must(t, o).Checks {
			if c.Pass == slices.Contains(tc.fail, c.ID) {
				t.Errorf("%s: %s pass=%v (%s)", tc.name, c.Name, c.Pass, c.Says)
			}
		}
	}
}

func TestRepairFixesMembership(t *testing.T) {
	o := all("draft", "recent-buyers", "social")
	o.Repair = true
	res := must(t, o)
	if res.Repaired == nil || res.Holds != res.Desired || res.InSync != res.Desired {
		t.Fatalf("not reconciled: %+v holds=%d desired=%d", res.Repaired, res.Holds, res.Desired)
	}
	if res.Checks[0].Pass {
		t.Fatal("repair cannot undo a duplicate upload")
	}
}

func TestUnknownInput(t *testing.T) {
	if _, err := Start(Contacts(), Options{Audience: "x", Destination: "social", Worker: "draft"}); err == nil {
		t.Fatal("want error")
	}
}
