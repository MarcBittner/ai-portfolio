package web_test

import (
	"bytes"
	"context"
	"encoding/json"
	"io"
	"net/http"
	"net/http/cookiejar"
	"net/http/httptest"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"

	"cutoffcheck/internal/code"
	"cutoffcheck/internal/netmodel"
	"cutoffcheck/internal/pipeline"
	"cutoffcheck/internal/web"
)

func start(t *testing.T) string {
	t.Helper()
	binary := os.Getenv("TF_ACC_TERRAFORM_PATH")
	if os.Getenv("TF_ACC") == "" || binary == "" {
		t.Skip("set TF_ACC=1 and TF_ACC_TERRAFORM_PATH to run Terraform")
	}
	root := t.TempDir()
	plugin := filepath.Join(root, "provider")
	if out, err := exec.Command("go", "build", "-o", plugin, "../../cmd/terraform-provider-netlab").CombinedOutput(); err != nil {
		t.Fatalf("%v: %s", err, out)
	}
	mirror := filepath.Join(root, "mirror")
	if err := pipeline.InstallProvider(plugin, mirror); err != nil {
		t.Fatal(err)
	}
	s, err := web.New(web.Options{Network: "../../network", Work: filepath.Join(root, "work"), Mirror: mirror, Terraform: binary})
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(s.Close)
	if err := s.Prepare(context.Background()); err != nil {
		t.Fatal(err)
	}
	server := httptest.NewServer(s.Handler())
	t.Cleanup(server.Close)
	return server.URL
}

type visitor struct {
	t    *testing.T
	base string
	http *http.Client
}

func visit(t *testing.T, base string) visitor {
	jar, _ := cookiejar.New(nil)
	return visitor{t, base, &http.Client{Jar: jar}}
}

func (v visitor) do(method, path, body string) (int, web.State, string) {
	v.t.Helper()
	req, _ := http.NewRequest(method, v.base+path, strings.NewReader(body))
	if method == http.MethodPost {
		req.Header.Set("Content-Type", "application/json")
	}
	res, err := v.http.Do(req)
	if err != nil {
		v.t.Fatal(err)
	}
	defer res.Body.Close()
	raw, _ := io.ReadAll(res.Body)
	var st web.State
	_ = json.NewDecoder(bytes.NewReader(raw)).Decode(&st)
	return res.StatusCode, st, string(raw)
}

func (v visitor) check(target, field, value string) web.State {
	v.t.Helper()
	status, st, raw := v.do("POST", "/api/check", `{"target":"`+target+`","field":"`+field+`","value":"`+value+`"}`)
	if status != 200 {
		v.t.Fatalf("%d %s", status, raw)
	}
	return st
}

func current(st web.State, target, field string) string {
	for _, t := range st.Choices {
		if t.ID == target {
			for _, f := range t.Fields {
				if f.ID == field {
					return f.Current
				}
			}
		}
	}
	return ""
}

func TestAVisit(t *testing.T) {
	base := start(t)
	a, b := visit(t, base), visit(t, base)

	_, first, _ := a.do("GET", "/api/state", "")
	r := first.Result
	if !first.Ready || r == nil || r.Verdict != "stopped" || r.Headline != "Stopped: warehouse scanners lose the order system and the name server" {
		t.Fatalf("opening %+v", r)
	}
	if last := r.Path.Hops[len(r.Path.Hops)-1]; last.OK || last.Device != "edge" || len(r.Lines) != 2 || !strings.Contains(r.Plan, "Plan: 0 to add, 1 to change, 0 to destroy.") {
		t.Fatalf("path %+v lines %+v plan %s", last, r.Lines, r.Plan)
	}

	stopped := a.check("core_warehouse", "destination", "10.20.16.0/20")
	if stopped.Result.Verdict != "stopped" || current(stopped, "core_warehouse", "destination") != "10.20.0.0/19" {
		t.Fatalf("a stopped change must not be kept: %+v", stopped.Result)
	}
	passed := a.check("core_warehouse", "destination", "10.20.0.0/16")
	if passed.Result.Verdict != "applied" || current(passed, "core_warehouse", "destination") != "10.20.0.0/16" {
		t.Fatalf("safe change: %+v", passed.Result)
	}
	if again := a.check("core_warehouse", "destination", "10.20.0.0/16"); again.Result.Verdict != "nochange" {
		t.Fatalf("same again: %+v", again.Result)
	}
	// The other visitor saw none of that.
	_, other, _ := b.do("GET", "/api/state", "")
	if current(other, "core_warehouse", "destination") != "10.20.0.0/19" || other.Result.Verdict != "stopped" {
		t.Fatal("visitors share a network")
	}

	for which, how := range map[string]string{"rule": "plan alone does not see it", "route": "own read of the device"} {
		status, st, raw := a.do("POST", "/api/hand", `{"which":"`+which+`"}`)
		if status != 200 || st.Result.Verdict != "restored" || len(st.Result.Found) != 1 || !strings.Contains(st.Result.Found[0], how) {
			t.Fatalf("%s: %d %s", which, status, raw)
		}
		if which == "rule" && (st.Result.OpenPieces == 0 || len(st.Result.Broken) != 1) {
			t.Fatalf("the rule opens the database: %+v", st.Result)
		}
		if which == "route" && st.Result.LostPieces == 0 {
			t.Fatalf("the route cuts the warehouse: %+v", st.Result)
		}
		// Put back: the code's own value now gives an empty plan.
		if next := a.check("core_warehouse", "destination", "10.20.0.0/16"); next.Result.Verdict != "nochange" || next.Result.LostPieces != 0 {
			t.Fatalf("after %s: %+v", which, next.Result)
		}
	}

	status, reset, _ := a.do("POST", "/api/reset", "{}")
	if status != 200 || current(reset, "core_warehouse", "destination") != "10.20.0.0/19" || reset.Result.Verdict != "stopped" {
		t.Fatal("reset does not bring back the first visit")
	}
}

func TestOnlyPicksFromTheListsAreAccepted(t *testing.T) {
	v := visit(t, start(t))
	for _, body := range []string{
		`{"target":"core_warehouse","field":"destination","value":"1.2.3.4/32"}`,
		`{"target":"core_warehouse","field":"device","value":"edge"}`,
		`{"target":"../x","field":"remove","value":"remove"}`,
		`{"target":"core_warehouse","field":"destination","value":"` + strings.Repeat("a", 2000) + `"}`,
		`not json`,
	} {
		if status, _, raw := v.do("POST", "/api/check", body); status != 422 {
			t.Errorf("%.60s: %d %s", body, status, raw)
		}
	}
	if status, _, _ := v.do("POST", "/api/hand", `{"which":"rm"}`); status != 422 {
		t.Error("unknown hand accepted")
	}
	res, err := http.Post(v.base+"/api/reset", "text/plain", strings.NewReader("{}"))
	if err != nil || res.StatusCode != 415 {
		t.Error("a plain form post must be refused")
	}
}

// Every choice the page offers must be something Terraform and the check can take.
func TestEveryChoiceBuildsANetwork(t *testing.T) {
	res, err := code.Load("../../network")
	if err != nil {
		t.Fatal(err)
	}
	var topo netmodel.Topology
	raw, _ := os.ReadFile("../../network/topology.json")
	if err := json.Unmarshal(raw, &topo); err != nil {
		t.Fatal(err)
	}
	choices := web.Choices(topo, res)
	if len(choices) != 55 {
		t.Fatalf("25 routes and 30 rules, got %d", len(choices))
	}
	for _, c := range choices {
		for _, f := range c.Fields {
			if f.ID == "remove" {
				continue
			}
			found := false
			for _, v := range f.Values {
				found = found || v.Value == f.Current
			}
			if !found {
				t.Errorf("%s %s: current value missing", c.ID, f.ID)
			}
		}
	}
}

// The page never shows Terraform's "null" or the provider's id.
func TestTheShownPlanHasNoNullsAndNoIds(t *testing.T) {
	v := visit(t, start(t))
	r := v.check("fw_nobody_else_database", "remove", "remove").Result
	if r.Verdict != "stopped" || strings.Contains(r.Plan, "null") || strings.Contains(r.Plan, " id ") || !strings.Contains(r.Plan, "1 to destroy") {
		t.Fatalf("%s\n%s", r.Verdict, r.Plan)
	}
	if strings.Contains(r.Summary, "icmp") || !strings.Contains(r.Summary, "the database") || r.Headline != "Stopped: this change breaks a written standard" {
		t.Fatal(r.Summary)
	}
}
