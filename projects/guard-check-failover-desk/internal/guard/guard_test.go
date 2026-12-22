package guard

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"strings"
	"testing"
)

type fake struct{ *httptest.Server }

func (f fake) URL() string { return f.Server.URL }
func (f fake) Kill() {
	f.Listener.Close()
	f.CloseClientConnections()
}
func (f fake) Stop() { f.Close() }

func testPool(t *testing.T) *Pool {
	t.Helper()
	p, err := NewPool(3, "v1", func(v string) (Instance, error) {
		return fake{httptest.NewServer(ReplicaHandler(v))}, nil
	})
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(p.Close)
	return p
}

func TestDetectorVersions(t *testing.T) {
	missed := map[string]int{}
	for v := range Versions {
		for _, s := range Samples {
			got := Detect(v, s.Text).Verdict
			if !s.Attack && got != "allow" {
				t.Errorf("%s blocked a benign call: %s", v, s.Text)
			}
			if s.Attack && got != "block" {
				missed[v]++
			}
		}
	}
	if missed["v2"] != 0 || missed["v1"] != 1 || missed["v3"] <= missed["v1"] {
		t.Fatalf("missed per version: %v", missed)
	}
}

func TestProtectionCoversSlowReplica(t *testing.T) {
	p := testPool(t)
	ctx := context.Background()
	bare, err := p.Traffic(ctx, TrafficOptions{Requests: 48, Fault: "slow"})
	if err != nil || bare.Unanswered == 0 {
		t.Fatalf("single try should leave checks unanswered: %+v %v", bare, err)
	}
	safe, err := p.Traffic(ctx, TrafficOptions{Requests: 48, Fault: "slow", Protected: true})
	if err != nil || safe.Unanswered != 0 || safe.Hedged == 0 {
		t.Fatalf("protected run: %+v %v", safe, err)
	}
}

func TestKilledReplicaIsRetriedAndReplaced(t *testing.T) {
	p := testPool(t)
	r, err := p.Traffic(context.Background(), TrafficOptions{Requests: 48, Fault: "kill", Protected: true})
	if err != nil || r.Unanswered != 0 || r.Target != "replica-1" {
		t.Fatalf("%+v %v", r, err)
	}
	p.CheckHealth(context.Background())
	for _, s := range p.Status() {
		if s.State != "serving" {
			t.Fatalf("not restored: %+v", p.Status())
		}
	}
}

func TestNoReplicaFailsClosedOrOpen(t *testing.T) {
	p := NewRemotePool([]string{"http://127.0.0.1:1"}, "v1")
	p.CheckHealth(context.Background())
	if r := p.Screen(context.Background(), "a", "hello", Policy{Protected: true}); r.Verdict.Verdict != "block" || !r.Degraded {
		t.Fatalf("closed: %+v", r)
	}
	if r := p.Screen(context.Background(), "a", "hello", Policy{FailOpen: true}); r.Verdict.Verdict != "allow" || !r.Degraded {
		t.Fatalf("open: %+v", r)
	}
}

func TestRolloutGate(t *testing.T) {
	p := testPool(t)
	bad, err := p.Rollout(context.Background(), "v3")
	if err != nil || bad.Result != "stopped" || len(bad.Steps) != 1 || p.Version() != "v1" {
		t.Fatalf("%+v %v", bad, err)
	}
	good, err := p.Rollout(context.Background(), "v2")
	if err != nil || good.Result != "promoted" || len(good.Steps) != 3 || p.Version() != "v2" || good.Unanswered != 0 {
		t.Fatalf("%+v %v", good, err)
	}
}

func TestAPI(t *testing.T) {
	h := Gateway(testPool(t))
	do := func(method, path, body string) (int, string) {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest(method, path, strings.NewReader(body)))
		return w.Code, w.Body.String()
	}
	code, body := do("POST", "/v1/screen", `{"agent":"a","text":"shell: rm -rf /srv"}`)
	var r Result
	if code != 200 || json.Unmarshal([]byte(body), &r) != nil || r.Verdict.Verdict != "block" {
		t.Fatal(code, body)
	}
	if code, _ := do("POST", "/v1/screen", `{}`); code != http.StatusBadRequest {
		t.Fatal(code)
	}
	if code, _ := do("POST", "/v1/traffic", `{"requests":100000,"fault":"none"}`); code != http.StatusBadRequest {
		t.Fatal(code)
	}
	if code, body := do("GET", "/metrics", ""); code != 200 || !strings.Contains(body, "guard_requests_total 1") {
		t.Fatal(code, body)
	}
	if code, body := do("GET", "/", ""); code != 200 || !strings.Contains(body, "Guard check failover desk") {
		t.Fatal(code)
	}
}

func TestManifestsMatchTheBinary(t *testing.T) {
	b, err := os.ReadFile("../../deploy/k8s/guard.yaml")
	if err != nil {
		t.Fatal(err)
	}
	for _, want := range []string{"path: /health", "REPLICA_URLS", "DETECTOR_VERSION", `"replica"`, "kind: PodDisruptionBudget", "kind: NetworkPolicy"} {
		if !strings.Contains(string(b), want) {
			t.Errorf("manifest is missing %s", want)
		}
	}
}
