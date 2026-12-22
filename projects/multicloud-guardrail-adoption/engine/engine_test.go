package engine_test

import (
	"context"
	"testing"

	"guardrailadoption/engine"
	"guardrailadoption/estate"
)

func eval(t *testing.T, e *engine.Engine, team string, paved bool) map[string]bool {
	t.Helper()
	tf, k8s := estate.Files(team, paved)
	res, err := engine.ParseTerraform("main.tf", tf)
	if err != nil {
		t.Fatal(err)
	}
	objs, err := engine.ParseKubernetes(k8s)
	if err != nil {
		t.Fatal(err)
	}
	vs, err := e.Evaluate(context.Background(), engine.Input{TF: res, K8s: objs})
	if err != nil {
		t.Fatal(err)
	}
	got := map[string]bool{}
	for _, v := range vs {
		got[v.Control] = true
	}
	return got
}

func TestPavedRoadPassesEveryControl(t *testing.T) {
	e, err := engine.New(estate.Released())
	if err != nil {
		t.Fatal(err)
	}
	for _, team := range estate.Teams {
		if got := eval(t, e, team.ID, true); len(got) != 0 {
			t.Errorf("%s paved road still fails %v", team.ID, got)
		}
	}
}

func TestEveryControlCatchesSomething(t *testing.T) {
	e, err := engine.New(estate.Released())
	if err != nil {
		t.Fatal(err)
	}
	seen := map[string]bool{}
	for _, team := range estate.Teams {
		for c := range eval(t, e, team.ID, false) {
			seen[c] = true
		}
	}
	for _, c := range engine.Controls {
		if !seen[c.ID] {
			t.Errorf("no team fails %s", c.ID)
		}
	}
}

func TestSignatureIsBoundToTheDigest(t *testing.T) {
	img := estate.Released()[0]
	e, err := engine.New([]string{img})
	if err != nil {
		t.Fatal(err)
	}
	if !e.Signed(img) {
		t.Fatal("released image rejected")
	}
	if e.Signed(img+"0") || e.Signed("registry.example.net/ads/bidder:latest") {
		t.Fatal("unreleased image accepted")
	}
}
