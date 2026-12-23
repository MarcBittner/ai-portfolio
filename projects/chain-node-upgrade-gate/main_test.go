package main

import (
	"context"
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"os"
	"strings"
	"testing"
)

func TestFaultyReleasesPassTheWebGateAndServeWrongData(t *testing.T) {
	for _, rel := range []string{"stall", "peers", "fork"} {
		r := simulate(rel, gateWeb)
		if r.Outcome != "completed" || r.NodesOnNew != nodeCount || r.WorstBadReads != 100 {
			t.Errorf("%s: %s, %d on new, %d%% bad", rel, r.Outcome, r.NodesOnNew, r.WorstBadReads)
		}
		if (rel == "fork") != (r.IndexerBadRows > 0) {
			t.Errorf("%s: %d bad indexer blocks", rel, r.IndexerBadRows)
		}
	}
}

func TestChainGateStopsFaultyReleasesAtTheCanary(t *testing.T) {
	for _, rel := range []string{"stall", "peers", "fork"} {
		r := simulate(rel, gateChain)
		if r.Outcome != "rolled back" || r.NodesOnNew != 0 || r.WorstBadReads != 0 || r.IndexerBadRows != 0 {
			t.Errorf("%s: %+v", rel, r.Incident)
		}
		if !strings.Contains(r.Incident.Title, "batch 1 of 4") || r.MinInService != nodeCount-1 {
			t.Errorf("%s: %s, min %d", rel, r.Incident.Title, r.MinInService)
		}
		last := r.Frames[len(r.Frames)-1]
		for _, n := range last.Nodes {
			if !n.InService || n.Version != oldVersion || len(failures(gateChain, n.Observation)) != 0 {
				t.Errorf("%s: %s not restored: %+v", rel, n.Name, n)
			}
		}
	}
}

func TestGoodReleaseCompletesBehindTheChainGate(t *testing.T) {
	r := simulate("good", gateChain)
	if r.Outcome != "completed" || r.NodesOnNew != nodeCount || r.WorstBadReads != 0 || r.MinInService < 4 {
		t.Fatalf("%s, %d on new, %d%% bad, min %d", r.Outcome, r.NodesOnNew, r.WorstBadReads, r.MinInService)
	}
}

func TestCommittedAlertRulesMatchTheGate(t *testing.T) {
	b, err := os.ReadFile("deploy/alerts.yaml")
	if err != nil || string(b) != alertRules() {
		t.Fatalf("deploy/alerts.yaml is stale: run `go run . alerts > deploy/alerts.yaml` (%v)", err)
	}
}

func fakeNode(height, peers int, salt string) *httptest.Server {
	return httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		var q struct {
			Method string `json:"method"`
			Params []any  `json:"params"`
		}
		_ = json.NewDecoder(r.Body).Decode(&q)
		var res any
		switch q.Method {
		case "eth_blockNumber":
			res = fmt.Sprintf("0x%x", height)
		case "eth_syncing":
			res = false
		case "net_peerCount":
			res = fmt.Sprintf("0x%x", peers)
		case "eth_getBlockByNumber":
			res = map[string]string{"hash": fmt.Sprintf("%s-%v", salt, q.Params[0])}
		}
		writeJSON(w, 200, map[string]any{"jsonrpc": "2.0", "id": 1, "result": res})
	}))
}

func TestProbeAgainstJSONRPC(t *testing.T) {
	ref := fakeNode(1000, 25, "a")
	defer ref.Close()
	cases := []struct {
		height, peers int
		salt, want    string
	}{
		{999, 25, "a", ""},
		{900, 25, "a", "100 blocks behind"},
		{1000, 2, "a", "2 peers"},
		{1000, 25, "b", "hash differs"},
	}
	for _, c := range cases {
		node := fakeNode(c.height, c.peers, c.salt)
		o, err := observe(context.Background(), node.URL, ref.URL)
		node.Close()
		if err != nil {
			t.Fatal(err)
		}
		got := strings.Join(failures(gateChain, o), "; ")
		if (c.want == "" && got != "") || !strings.Contains(got, c.want) {
			t.Errorf("%+v: %q", c, got)
		}
		if len(failures(gateWeb, o)) != 0 {
			t.Errorf("%+v: web gate should pass", c)
		}
	}
	if code := probe([]string{"--rpc", "http://127.0.0.1:1", "--reference", ref.URL}); code != 1 {
		t.Errorf("dead node: exit %d", code)
	}
}

func TestAPI(t *testing.T) {
	h := handler()
	for path, want := range map[string]int{"/health": 200, "/": 200, "/api/releases": 200, "/alerts.yaml": 200, "/api/run?release=fork&gate=chain": 200, "/api/run?release=x&gate=web": 422} {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest("GET", path, nil))
		if w.Code != want {
			t.Errorf("%s: %d", path, w.Code)
		}
	}
}
