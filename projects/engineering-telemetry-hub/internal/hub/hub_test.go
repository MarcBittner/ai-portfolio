package hub

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"strings"
	"testing"
	"time"

	"telemetryhub/config"
)

func cfg(t *testing.T) Config {
	t.Helper()
	c, err := LoadConfig(config.Ownership)
	if err != nil {
		t.Fatal(err)
	}
	return c
}

func results(outcomes ...string) []Result {
	var out []Result
	for i, o := range outcomes {
		commit, status, _ := strings.Cut(o, ":")
		out = append(out, Result{Service: "gpu-scheduler", Name: "T", Release: "r", Commit: commit, Status: status,
			Started: time.Unix(int64(i), 0)})
	}
	return out
}

func TestVerdicts(t *testing.T) {
	cases := []struct {
		name, want string
		rows       []Result
	}{
		{"retry on one commit is flaky", "flaky", results("a:failed", "a:passed", "b:passed")},
		{"a fix on a new commit is not flaky", "healthy", results("a:failed", "b:passed")},
		{"failing on the newest commit is broken", "broken", results("a:passed", "b:failed", "b:failed")},
		{"broken wins over an older flake", "broken", results("a:failed", "a:passed", "b:failed")},
		{"skips are ignored", "healthy", results("a:passed", "b:skipped")},
	}
	for _, c := range cases {
		got := Tests(c.rows, cfg(t))
		if len(got) != 1 || got[0].Verdict != c.want {
			t.Errorf("%s: got %+v", c.name, got)
		}
	}
}

func TestBaselineNeedsEveryRecentSampleAboveTheBand(t *testing.T) {
	series := func(tail ...float64) []Sample {
		var out []Sample
		values := append([]float64{100, 104, 98, 102, 101, 99, 103, 100, 97, 102}, tail...)
		for _, v := range values {
			out = append(out, Sample{"gpu-scheduler", "prod", "p95_latency_ms", v, time.Time{}})
		}
		return out
	}
	for _, c := range []struct {
		tail []float64
		want string
	}{
		{[]float64{101, 99, 100}, "normal"},
		{[]float64{100, 300, 101}, "normal"},
		{[]float64{180, 190, 200}, "drifting"},
		{[]float64{180, 190}, "learning"},
	} {
		if got := Baselines(series(c.tail...), cfg(t))[0].State; got != c.want {
			t.Errorf("%v: got %s, want %s", c.tail, got, c.want)
		}
	}
}

func TestParseJUnit(t *testing.T) {
	got, err := ParseJUnit(strings.NewReader(`<testsuites><testsuite name="s">
		<testcase name="a" time="1.5"/><testcase name="b"><error/></testcase>
		<testcase name="c" classname="k"><skipped/></testcase></testsuite></testsuites>`))
	if err != nil {
		t.Fatal(err)
	}
	want := []Case{{"s", "a", "passed", 1500}, {"s", "b", "failed", 0}, {"k", "c", "skipped", 0}}
	if len(got) != 3 || got[0] != want[0] || got[1] != want[1] || got[2] != want[2] {
		t.Fatalf("got %+v", got)
	}
	for _, bad := range []string{"<testsuite><testcase", `<testcase name="a" time="NaN"/>`} {
		if _, err := ParseJUnit(strings.NewReader(bad)); err == nil {
			t.Errorf("%q was accepted", bad)
		}
	}
}

func TestSeedTellsTheStory(t *testing.T) {
	runs, samples := SeedData(time.Now())
	var rows []Result
	for _, r := range runs {
		if err := r.Validate(cfg(t), time.Now()); err != nil {
			t.Fatal(err)
		}
		for _, c := range r.Cases {
			rows = append(rows, Result{r.Service, c.Suite, c.Name, r.Release, r.Commit, c.Status, c.DurationMS, r.Started})
		}
	}
	verdicts := map[string]string{}
	for _, h := range Tests(rows, cfg(t)) {
		if h.Verdict != "healthy" {
			verdicts[h.Name] = h.Verdict
		}
	}
	if len(verdicts) != 3 || verdicts["TestQuotaAdmission"] != "broken" || verdicts["TestLeaseRenewalUnderContention"] != "flaky" {
		t.Errorf("verdicts: %v", verdicts)
	}
	if reg := Regressions(rows, cfg(t)); len(reg) != 1 || reg[0].Name != "TestRollingControlPlaneUpgrade" {
		t.Errorf("regressions: %+v", reg)
	}
	for _, b := range Baselines(samples, cfg(t)) {
		if b.State != "normal" {
			t.Errorf("seeded baseline is %s: %+v", b.State, b)
		}
	}
}

func TestAPIAgainstPostgres(t *testing.T) {
	url := os.Getenv("DATABASE_URL")
	if url == "" {
		t.Skip("DATABASE_URL not set")
	}
	ctx := context.Background()
	store, err := Open(ctx, url)
	if err != nil {
		t.Fatal(err)
	}
	defer store.Close()
	srv := NewServer(store, cfg(t))
	if err := srv.Reset(ctx); err != nil {
		t.Fatal(err)
	}
	h := srv.Handler()
	call := func(method, path, kind, body string) *httptest.ResponseRecorder {
		req := httptest.NewRequest(method, path, strings.NewReader(body))
		req.Header.Set("Content-Type", kind)
		rec := httptest.NewRecorder()
		h.ServeHTTP(rec, req)
		return rec
	}
	overview := func() (o Overview) {
		if err := json.Unmarshal(call("GET", "/api/v1/overview", "", "").Body.Bytes(), &o); err != nil {
			t.Fatal(err)
		}
		return o
	}
	verdict := func(name string) string {
		for _, x := range overview().Tests {
			if x.Name == name {
				return x.Verdict
			}
		}
		return ""
	}

	const name = "TestTopologyAwarePlacement"
	path := "/api/v1/runs?service=gpu-scheduler&env=dev&release=v0.10.0&commit=abc&ci_run=ci-9&attempt="
	if got := call("POST", path+"1", "application/xml", `<testcase classname="scheduler" name="`+name+`"><failure/></testcase>`); got.Code != 201 {
		t.Fatal(got.Code, got.Body)
	}
	pass := `<testcase classname="scheduler" name="` + name + `"/>`
	if got := call("POST", path+"2", "application/xml", pass); got.Code != 201 {
		t.Fatal(got.Code, got.Body)
	}
	if got := verdict(name); got != "flaky" {
		t.Fatalf("verdict %q", got)
	}
	before, _ := store.Daily(ctx)
	if got := call("POST", path+"2", "application/xml", pass); got.Code != 200 || !strings.Contains(got.Body.String(), `"duplicate":true`) {
		t.Fatal(got.Code, got.Body)
	}
	after, _ := store.Daily(ctx)
	if before[len(before)-1] != after[len(after)-1] {
		t.Fatal("a repeated report changed the rollup")
	}

	if got := call("POST", "/api/v1/runs", "application/json", `{"service":"unknown"}`); got.Code != 422 {
		t.Fatal(got.Code)
	}
	if got := call("POST", path+"3", "application/xml", strings.Repeat(" ", maxBody+1)); got.Code != 413 {
		t.Fatal(got.Code)
	}

	slow := `[{"service":"inference-gateway","env":"staging","metric":"p95_latency_ms","value":452},
		{"service":"inference-gateway","env":"staging","metric":"p95_latency_ms","value":468},
		{"service":"inference-gateway","env":"staging","metric":"p95_latency_ms","value":481}]`
	if got := call("POST", "/api/v1/samples", "application/json", slow); got.Code != 201 {
		t.Fatal(got.Code, got.Body)
	}
	top := overview().Baselines[0]
	if top.State != "drifting" || top.Channel != "#model-serving-oncall" {
		t.Fatalf("%+v", top)
	}
	if m := call("GET", "/metrics", "", "").Body.String(); !strings.Contains(m, "telemetry_baselines_drifting 1") {
		t.Fatal("drift gauge missing")
	}

	rollups, _ := store.Daily(ctx)
	removed, err := store.Purge(ctx, time.Now().Add(time.Hour))
	if err != nil || removed == 0 {
		t.Fatal(removed, err)
	}
	kept, _ := store.Daily(ctx)
	if len(kept) != len(rollups) || len(overview().Tests) != 0 {
		t.Fatal("retention must drop raw results and keep rollups")
	}
	if got := call("GET", "/health", "", ""); got.Code != http.StatusOK {
		t.Fatal(got.Code)
	}
}
