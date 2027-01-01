package web

import (
	"bytes"
	"encoding/json"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync"
	"testing"

	"controller-crash-point-lab/internal/controller"
	"controller-crash-point-lab/internal/lab"
	"controller-crash-point-lab/internal/scenario"
)

func post(t *testing.T, url string, body any) (int, []byte) {
	t.Helper()
	b, err := json.Marshal(body)
	if err != nil {
		t.Fatal(err)
	}
	r, err := http.Post(url, "application/json", bytes.NewReader(b))
	if err != nil {
		t.Fatal(err)
	}
	defer r.Body.Close()
	out, err := io.ReadAll(r.Body)
	if err != nil {
		t.Fatal(err)
	}
	return r.StatusCode, out
}

func explore(t *testing.T, url string, g controller.Guards) (report *lab.Report, cells []lab.Cell, others []Other, done bool) {
	t.Helper()
	text, _ := scenario.Sample("shrink")
	code, out := post(t, url+"/api/explore", request{Manifests: text, Guards: g})
	if code != http.StatusOK {
		t.Fatalf("%d %s", code, out)
	}
	for _, l := range bytes.Split(bytes.TrimSpace(out), []byte("\n")) {
		var m line
		if err := json.Unmarshal(l, &m); err != nil {
			t.Fatal(err)
		}
		switch {
		case m.Error != "":
			t.Fatal(m.Error)
		case m.Cell != nil:
			cells = append(cells, *m.Cell)
		case m.Report != nil:
			report = m.Report
		case m.Other != nil:
			others = append(others, *m.Other)
		}
		done = done || m.Done
	}
	return report, cells, others, done
}

func TestTwoVisitorsGetTheirOwnGrid(t *testing.T) {
	srv := httptest.NewServer(New())
	defer srv.Close()
	open := controller.AllGuards()
	open.Fence = false
	var wg sync.WaitGroup
	for _, g := range []controller.Guards{controller.AllGuards(), open, controller.AllGuards(), open} {
		wg.Go(func() {
			report, cells, others, done := explore(t, srv.URL, g)
			if !done || len(cells) != len(report.Writes)*len(lab.Faults) || len(others) != 4 {
				t.Errorf("incomplete: %d cells, %d others, done %v", len(cells), len(others), done)
			}
			if (report.BadRuns == 0) != g.Fence {
				t.Errorf("guards %+v: %d bad runs", g, report.BadRuns)
			}
			for _, o := range others {
				if o.Guard == "fence" && (o.On == g.Fence || (o.BadRuns == 0) != o.On) {
					t.Errorf("guards %+v: fence the other way is %+v", g, o)
				}
			}
		})
	}
	wg.Wait()
}

func TestReplayTellsWhatTheCellSays(t *testing.T) {
	srv := httptest.NewServer(New())
	defer srv.Close()
	g := controller.AllGuards()
	g.Fence, g.LiveCheck = false, false
	text, _ := scenario.Sample("shrink")
	_, cells, _, _ := explore(t, srv.URL, g)
	for _, c := range cells {
		code, out := post(t, srv.URL+"/api/replay", request{Manifests: text, Guards: g, Schedule: c.Schedule})
		var run lab.Run
		if err := json.Unmarshal(out, &run); err != nil || code != http.StatusOK {
			t.Fatalf("%d %v", code, err)
		}
		found := c.Harm == nil && len(run.Harms) == 0
		for _, h := range run.Harms {
			found = found || c.Harm != nil && h == *c.Harm
		}
		if !found {
			t.Errorf("cell %+v %v, story %v", c, c.Harm, run.Harms)
		}
	}
}

func TestBadRequestsAreRefusedInWords(t *testing.T) {
	srv := httptest.NewServer(New())
	defer srv.Close()
	text, _ := scenario.Sample("shrink")
	all := controller.AllGuards()
	cases := []struct {
		path string
		body any
		want string
	}{
		{"/api/explore", "text", "not the JSON"},
		{"/api/explore", request{}, "at least one Machine"},
		{"/api/explore", request{Manifests: strings.Repeat("a", 3*scenario.MaxBytes)}, "the manifests are longer than 32 KB"},
		{"/api/explore", request{Manifests: "a: ["}, "not valid YAML"},
		{"/api/replay", request{Manifests: text, Guards: all}, "a write from 1 on"},
		{"/api/replay", request{Manifests: text, Guards: all, Schedule: lab.Schedule{Write: 1, Fault: "flood"}}, "known fault"},
		{"/api/replay", request{Manifests: text, Guards: all, Schedule: lab.Schedule{Write: 9999, Fault: lab.Crash}}, "makes only"},
	}
	for _, c := range cases {
		code, out := post(t, srv.URL+c.path, c.body)
		if code != http.StatusUnprocessableEntity || !strings.Contains(string(out), c.want) {
			t.Errorf("%s: %d %s, wanted %q", c.path, code, out, c.want)
		}
	}
	for path, want := range map[string]int{"/health": 200, "/": 200, "/app.js": 200, "/api/samples/handover": 200, "/api/samples/none": 404, "/api/samples/..%2fscenario": 404, "/nothing": 404} {
		r, err := http.Get(srv.URL + path)
		if err != nil {
			t.Fatal(err)
		}
		r.Body.Close()
		if r.StatusCode != want || want == 200 && r.Header.Get("Cache-Control") != "private, no-store" {
			t.Errorf("%s: %d %q", path, r.StatusCode, r.Header.Get("Cache-Control"))
		}
	}
}
