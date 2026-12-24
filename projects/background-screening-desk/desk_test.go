package main

import (
	"context"
	"net/http"
	"net/http/httptest"
	"os"
	"strings"
	"testing"
	"time"
)

func TestDecide(t *testing.T) {
	now := time.Date(2026, 6, 1, 0, 0, 0, 0, time.UTC)
	c := Candidate{Name: "Ana Cole", DOB: "1990-01-01", State: "TX"}
	base := Record{NameOnRecord: "Ana Cole", DOBOnRecord: "1990-01-01", Disposition: "convicted", DisposedOn: "2022-01-01"}
	for name, tc := range map[string]struct {
		state string
		edit  func(*Record)
		want  string
	}{
		"match":                   {"TX", func(*Record) {}, Report},
		"other birth date":        {"TX", func(r *Record) { r.DOBOnRecord = "1970-01-01" }, Exclude},
		"no birth date":           {"TX", func(r *Record) { r.DOBOnRecord = "" }, Review},
		"other name":              {"TX", func(r *Record) { r.NameOnRecord = "Anna Cole" }, Review},
		"expunged":                {"TX", func(r *Record) { r.Disposition = "expunged" }, Exclude},
		"old dismissal":           {"TX", func(r *Record) { r.Disposition, r.DisposedOn = "dismissed", "2015-01-01" }, Exclude},
		"old conviction":          {"TX", func(r *Record) { r.DisposedOn = "2015-01-01" }, Report},
		"old conviction in CA":    {"CA", func(r *Record) { r.DisposedOn = "2015-01-01" }, Exclude},
		"pending":                 {"TX", func(r *Record) { r.Disposition = "pending" }, Review},
		"reviewer cannot unseal":  {"TX", func(r *Record) { r.Disposition, r.ReviewerDecision = "expunged", "include" }, Exclude},
		"reviewer excludes match": {"TX", func(r *Record) { r.ReviewerDecision = "exclude" }, Exclude},
	} {
		r := base
		tc.edit(&r)
		cand := c
		cand.State = tc.state
		if got, why := Decide(cand, r, now); got != tc.want {
			t.Errorf("%s: got %s (%s), want %s", name, got, why, tc.want)
		}
	}
}

func TestBusinessDaysSkipWeekends(t *testing.T) {
	friday := time.Date(2026, 12, 4, 12, 0, 0, 0, time.UTC)
	if got := AddBusinessDays(friday, 5).Format(day); got != "2026-12-11" {
		t.Fatal(got)
	}
}

func TestGroundedRejectsInventedNumbers(t *testing.T) {
	items := []Record{{CaseNumber: "CR-21-3308", DisposedOn: "2022-03-04", Offense: "Theft"}}
	facts := template(Candidate{Name: "A"}, items)
	if err := grounded(facts, items, facts); err != nil {
		t.Fatal(err)
	}
	if grounded(facts+" Reply within 30 days.", items, facts) == nil {
		t.Fatal("accepted an invented deadline")
	}
	if grounded("We found a theft case.", items, facts) == nil {
		t.Fatal("accepted a draft without the case number")
	}
	if grounded("Case CR-21-3308. You may dispute it.", items, facts) == nil {
		t.Fatal("accepted a draft without the rights wording")
	}
}

func testStore(t *testing.T) store {
	url := os.Getenv("DATABASE_URL")
	if url == "" {
		t.Skip("DATABASE_URL not set")
	}
	s, err := open(context.Background(), url)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(s.db.Close)
	return s
}

func want(t *testing.T, err error, part string) {
	t.Helper()
	if err == nil || !strings.Contains(err.Error(), part) {
		t.Fatalf("want error with %q, got %v", part, err)
	}
}

func ok(t *testing.T, err error) {
	t.Helper()
	if err != nil {
		t.Fatal(err)
	}
}

func TestOrderFlowAgainstPostgres(t *testing.T) {
	s := testStore(t)
	ctx := context.Background()
	o, err := load(ctx, s.db, 1, false)
	ok(t, err)
	if o.Checks[0].Status != "waiting" {
		t.Fatal("searches ran before consent")
	}
	want(t, s.sign(ctx, 1, "Someone Else", true), "full name")
	want(t, s.sign(ctx, 1, "Jordan Reyes", false), "Tick")
	ok(t, s.sign(ctx, 1, "jordan  reyes", true))
	want(t, s.sign(ctx, 1, "Jordan Reyes", true), "already signed")

	o, err = load(ctx, s.db, 2, false)
	ok(t, err)
	report, open := o.records()
	if len(report) != 1 || len(open) != 1 {
		t.Fatalf("report %d open %d", len(report), len(open))
	}
	want(t, s.preAdverse(ctx, 2, template(o.Candidate, report)), "review first")
	want(t, s.decide(ctx, 3, open[0].ID, "exclude", "Wrong person"), "no such record")
	ok(t, s.decide(ctx, 2, open[0].ID, "exclude", "No identifier beyond the name"))
	want(t, s.clear(ctx, 2), "nothing left")
	want(t, s.finalAdverse(ctx, 2), "pre-adverse notice first")
	want(t, s.preAdverse(ctx, 2, "Nothing here."), "does not match")
	ok(t, s.preAdverse(ctx, 2, template(o.Candidate, report)))
	want(t, s.finalAdverse(ctx, 2), "waiting period")
	ok(t, s.dispute(ctx, 2, true))
	ok(t, s.skipWait(ctx, 2))
	want(t, s.finalAdverse(ctx, 2), "open dispute")
	ok(t, s.dispute(ctx, 2, false))
	ok(t, s.finalAdverse(ctx, 2))

	ok(t, s.clear(ctx, 4))
	rows, err := s.queue(ctx)
	ok(t, err)
	if len(rows) != len(seeds) || rows[len(rows)-1].Stage == "review" {
		t.Fatalf("finished orders should sort last: %+v", rows)
	}
}

func TestHTTP(t *testing.T) {
	s := testStore(t)
	srv := httptest.NewServer(handler(s, ""))
	defer srv.Close()
	for path, code := range map[string]int{"/": 200, "/health": 200, "/api/queue": 200, "/api/orders/2": 200, "/api/orders/999": 404} {
		res, err := http.Get(srv.URL + path)
		ok(t, err)
		res.Body.Close()
		if res.StatusCode != code {
			t.Errorf("%s: %d", path, res.StatusCode)
		}
	}
	res, err := http.Post(srv.URL+"/api/orders/2/final", "application/json", strings.NewReader("{}"))
	ok(t, err)
	res.Body.Close()
	if res.StatusCode != http.StatusConflict {
		t.Fatal(res.StatusCode)
	}
}
