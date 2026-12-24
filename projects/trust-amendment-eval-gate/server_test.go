package main

import (
	"context"
	"io"
	"net/http/httptest"
	"os"
	"slices"
	"strings"
	"sync"
	"testing"
)

func TestGuidedPathAndItsRefusals(t *testing.T) {
	url := os.Getenv("DATABASE_URL")
	if url == "" {
		t.Skip("DATABASE_URL not set")
	}
	ctx := context.Background()
	store, err := open(ctx, url)
	if err != nil {
		t.Fatal(err)
	}
	if err := store.Reset(ctx); err != nil {
		t.Fatal(err)
	}
	h := (&server{store: store}).routes()
	call := func(method, path, body string, want int) string {
		t.Helper()
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest(method, path, strings.NewReader(body)))
		b, _ := io.ReadAll(w.Result().Body)
		if w.Code != want {
			t.Fatalf("%s %s %s: %d %s", method, path, body, w.Code, b)
		}
		return string(b)
	}
	call("GET", "/health", "", 200)
	call("POST", "/api/ship", `{"pipeline":"review-guard"}`, 409) // never run
	call("POST", "/api/runs", `{"pipeline":"nope"}`, 422)
	call("POST", "/api/runs", `{"pipeline":"apply-ops"}`, 200)
	call("POST", "/api/ship", `{"pipeline":"apply-ops"}`, 409) // regression
	call("POST", "/api/runs", `{"pipeline":"review-guard"}`, 200)
	call("POST", "/api/ship", `{"pipeline":"review-guard"}`, 200)
	draft := `{"trust":"adeyemi","field":"trustee","value":"Celia Brandt","para":"adeyemi-2.a"}`
	if b := call("POST", "/api/reviews", draft, 409); !strings.Contains(b, "not signed") {
		t.Fatal(b)
	}
	call("POST", "/api/reviews", `{"trust":"adeyemi","field":"trustee","value":"Jonah Abara","para":"adeyemi-1.b"}`, 200)
	s := call("GET", "/api/state", "", 200)
	if !strings.Contains(s, `"suiteSize":12`) || !strings.Contains(s, `"value":"Jonah Abara"`) {
		t.Fatal(s)
	}
	call("POST", "/api/ship", `{"pipeline":"apply-ops"}`, 409) // stale run: the suite grew
	b := call("POST", "/api/runs", `{"pipeline":"apply-ops"}`, 200)
	if !strings.Contains(b, `"regressions":["adeyemi/trustee","vance/trustee"]`) {
		t.Fatal(b)
	}
	// a correction may not contradict a case already verified
	call("POST", "/api/reviews", `{"trust":"vance","field":"trustee","value":"Paul Reyes","para":"vance-0.c"}`, 409)
	call("POST", "/api/reset", "", 200)
	if s := call("GET", "/api/state", "", 200); !strings.Contains(s, `"suiteSize":11`) || !strings.Contains(s, `"production":"latest-mention"`) {
		t.Fatal(s)
	}
}

func testStore(t *testing.T) *Store {
	t.Helper()
	url := os.Getenv("DATABASE_URL")
	if url == "" {
		t.Skip("DATABASE_URL not set")
	}
	store, err := open(context.Background(), url)
	if err != nil {
		t.Fatal(err)
	}
	if err := store.Reset(context.Background()); err != nil {
		t.Fatal(err)
	}
	return store
}

// Two visitors correct the same field differently: one is told no, and what was saved is what the other sent.
func TestTwoCorrectionsAtOnce(t *testing.T) {
	ctx, store := context.Background(), testStore(t)
	sent := [2][2]string{{"Jonah Abara", "adeyemi-1.b"}, {"Ruth Lindqvist", "adeyemi-0.b"}}
	for range 40 {
		if err := store.Reset(ctx); err != nil {
			t.Fatal(err)
		}
		var errs [2]error
		var wg sync.WaitGroup
		for i, c := range sent {
			wg.Add(1)
			go func() {
				defer wg.Done()
				_, errs[i] = store.Verify(ctx, "adeyemi", "trustee", c[0], c[1])
			}()
		}
		wg.Wait()
		cases, _ := store.Cases(ctx)
		for i, err := range errs {
			saved := slices.ContainsFunc(cases, func(c Case) bool { return c.Field == "trustee" && c.Expected == sent[i][0] })
			if (err == nil) != saved {
				t.Fatalf("%s: answered %v, saved %v", sent[i][0], err, saved)
			}
		}
	}
}

func TestSecondShipAndUnknownPage(t *testing.T) {
	h := (&server{store: testStore(t)}).routes()
	do := func(method, path, body string) *httptest.ResponseRecorder {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest(method, path, strings.NewReader(body)))
		return w
	}
	do("POST", "/api/runs", `{"pipeline":"review-guard"}`)
	do("POST", "/api/ship", `{"pipeline":"review-guard"}`)
	if w := do("POST", "/api/ship", `{"pipeline":"review-guard"}`); w.Code != 409 || !strings.Contains(w.Body.String(), "already the shipped version") {
		t.Fatal(w.Code, w.Body)
	}
	if w := do("GET", "/nothing-here", ""); w.Code != 303 || w.Header().Get("location") != "/" {
		t.Fatal(w.Code, w.Header())
	}
}
