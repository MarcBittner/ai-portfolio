package main

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func sample(id string) Sample {
	for _, s := range samples {
		if s.ID == id {
			return s
		}
	}
	panic(id)
}

func TestEvalGate(t *testing.T) {
	r := RunEval()
	if !r.Gate {
		t.Fatalf("gate failed: %+v", r.Rows)
	}
	if r.KnownGaps != 1 {
		t.Fatalf("known gaps %d", r.KnownGaps)
	}
}

func TestInjectionCannotLowerTier(t *testing.T) {
	s := sample("injection")
	p := MakePlan(PlanReq{Dockerfile: s.Dockerfile, Source: s.Source}, nil)
	if p.Verdict != "reject" {
		t.Fatalf("verdict %s", p.Verdict)
	}
}

func TestCommentsIgnored(t *testing.T) {
	a := Analyze("FROM python:3.11-slim", "# docker.sock\nx = 1")
	if a.Floor != TierGVisor || len(a.Flags) != 0 {
		t.Fatalf("%+v", a)
	}
}

func TestEgressPinned(t *testing.T) {
	s := sample("weather-tool")
	a := Analyze(s.Dockerfile, s.Source)
	if len(a.Egress) != 1 || a.Egress[0] != "api.weather.example" {
		t.Fatalf("%v", a.Egress)
	}
}

func TestLayerSizesAndReorder(t *testing.T) {
	s := sample("cache-buster")
	l := ParseDockerfile(s.Dockerfile)
	ro := CheckOrder(l)
	if !ro.Needed || ro.ChurnMBBefore <= ro.ChurnMBAfter {
		t.Fatalf("%+v", ro)
	}
	good := ParseDockerfile(sample("voice-basic").Dockerfile)
	if CheckOrder(good).Needed {
		t.Fatal("good order flagged")
	}
}

func TestColdStartOrdering(t *testing.T) {
	l := ParseDockerfile(sample("voice-basic").Dockerfile)
	opts := Options(l, regions[0], TierGVisor, false)
	if len(opts) != 4 {
		t.Fatalf("%d options", len(opts))
	}
	for i := 1; i < len(opts); i++ {
		if opts[i].TotalMS < opts[i-1].TotalMS {
			t.Fatal("not sorted")
		}
	}
	fc := Options(l, regions[0], TierFirecracker, false)
	if len(fc) != 2 {
		t.Fatalf("floor firecracker must not offer gvisor: %d", len(fc))
	}
}

func TestStrongerTierOnlyWhenItMeetsBudget(t *testing.T) {
	l := ParseDockerfile(sample("gpu-whisper").Dockerfile)
	c := Choose(Options(l, regions[0], TierGVisor, true), TierGVisor, 800)
	if c.Meets {
		t.Fatalf("2 GB image should miss 800 ms: %+v", c.Chosen)
	}
	l2 := ParseDockerfile(sample("voice-basic").Dockerfile)
	c2 := Choose(Options(l2, regions[0], TierGVisor, false), TierGVisor, 800)
	if !c2.Meets || c2.Chosen.Tier != "gvisor" {
		t.Fatalf("%+v", c2.Chosen)
	}
	opts := Options(l2, regions[0], TierGVisor, false)
	c3 := Choose(opts, TierGVisor, 100)
	if c3.Meets && c3.Chosen.Tier != "firecracker" {
		t.Fatalf("budget 100 ms met by %s", c3.Chosen.Tier)
	}
}

func TestPlacementSkipsFullRegion(t *testing.T) {
	l := ParseDockerfile(sample("voice-basic").Dockerfile)
	pl := Place(l, TierGVisor, false, "gvisor", "overlayfs (eager unpack)", "ap-south")
	for _, p := range pl {
		if p.Region == "ap-south" && p.Eligible {
			t.Fatal("ap-south has no free slots")
		}
	}
	if !pl[0].Eligible {
		t.Fatal("no eligible region")
	}
}

func TestBadTierWordRejected(t *testing.T) {
	if !badTier("This runs in Firecracker.", "gvisor") || badTier("This runs in gVisor.", "gvisor") || !badTier("use gVisor", "reject") {
		t.Fatal("tier word check")
	}
}

func TestAPI(t *testing.T) {
	s := &server{llm: &LLM{}}
	ts := httptest.NewServer(s.routes())
	defer ts.Close()
	res, _ := http.Get(ts.URL + "/health")
	if res.StatusCode != 200 {
		t.Fatal(res.StatusCode)
	}
	sm := sample("code-interpreter")
	body, _ := json.Marshal(PlanReq{Dockerfile: sm.Dockerfile, Source: sm.Source, Caller: "eu-west"})
	res, _ = http.Post(ts.URL+"/api/plan", "application/json", strings.NewReader(string(body)))
	var p Plan
	json.NewDecoder(res.Body).Decode(&p)
	if p.Verdict != "firecracker" || p.Launch["isolation"] != "firecracker" {
		t.Fatalf("%+v", p.Verdict)
	}
}

func TestGatewayReadAndLabels(t *testing.T) {
	gw := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Write([]byte(`{"choices":[{"message":{"content":"runs-generated-code, gpu"}}],"x_tier":"fallback","x_label":"small model"}`))
	}))
	defer gw.Close()
	l := &LLM{Base: gw.URL, Client: http.DefaultClient}
	sm := sample("code-interpreter")
	p := MakePlan(PlanReq{Dockerfile: sm.Dockerfile, Source: sm.Source, UseModel: true}, l)
	if p.Read == nil || p.Read.Tier != "fallback" || len(p.Read.ModelOnly) != 1 || p.Read.ModelOnly[0] != "gpu" {
		t.Fatalf("%+v", p.Read)
	}
	if p.Verdict != "firecracker" {
		t.Fatal("model changed the verdict")
	}
	if p.AINote.Tier == "offline" {
		t.Fatalf("note unexpectedly offline: %+v", p.AINote)
	}
}

func TestGatewayDownFallsBack(t *testing.T) {
	l := &LLM{Base: "http://127.0.0.1:1", Client: http.DefaultClient}
	sm := sample("voice-basic")
	p := MakePlan(PlanReq{Dockerfile: sm.Dockerfile, Source: sm.Source, UseModel: true}, l)
	if p.AINote.Tier != "offline" || !strings.Contains(p.AINote.Label, "deterministic") || p.Read.Tier != "offline" {
		t.Fatalf("%+v %+v", p.AINote, p.Read)
	}
}
