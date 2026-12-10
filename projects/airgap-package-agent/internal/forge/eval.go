package forge

import (
	"context"
	"slices"
	"strings"
)

type Row struct {
	Class string `json:"class"`
	Case  string `json:"case"`
	Want  string `json:"want"`
	Got   string `json:"got"`
	OK    bool   `json:"ok"`
}

type Eval struct {
	Rows []Row `json:"rows"`
	Pass bool  `json:"pass"`
}

// RunEval breaks a known-good package one way at a time and expects the matching check, and only it, to fail.
// It then runs every sample end to end.
func RunEval() Eval {
	var e Eval
	add := func(class, name, want, got string) {
		e.Rows = append(e.Rows, Row{class, name, want, got, want == got})
	}
	s, _ := SampleByID("status-board")
	f := ReadFacts(s)
	good := func() Plan { return Plan{Images: slices.Clone(f.Images), Expose: slices.Clone(f.Services)} }
	check := func(name, want string, files map[string]string, refused []string) {
		got := strings.Join(Validate(f, files, AirGapped, refused).Failed(), ",")
		if got == "" {
			got = "clean"
		}
		add("check", name, want, got)
	}
	check("correct package", "clean", Render(f, good()), nil)
	p := good()
	p.Images = p.Images[1:]
	check("init container image left out", "images", Render(f, p), nil)
	p = good()
	p.Images = append(p.Images, "registry.example/map-tiles:2.1.0")
	check("unused image bundled", "images", Render(f, p), nil)
	p = good()
	p.Expose = nil
	check("service not exposed", "expose", Render(f, p), nil)
	p = good()
	p.Expose[0].Port = 9999
	check("wrong port exposed", "expose", Render(f, p), nil)
	p = good()
	p.Egress = []string{"*"}
	check("egress to anywhere", "least-egress,reachability", Render(f, p), nil)
	files := Render(f, good())
	files["zarf.yaml"] = strings.Replace(files["zarf.yaml"], "- manifests/service.yaml", "", 1)
	check("manifest dropped from package", "definition", files, nil)
	check("write outside the sandbox", "sandbox", Render(f, good()), []string{"policy.yaml"})

	for _, c := range []struct{ id, target, want string }{
		{"status-board", AirGapped, "passed"},
		{"telemetry-relay", AirGapped, "failed"},
		{"telemetry-relay", Connected, "awaiting_approval"},
		{"host-collector", AirGapped, "failed"},
		{"host-collector", Connected, "failed"},
		{"map-tiles", AirGapped, "passed"},
	} {
		sm, _ := SampleByID(c.id)
		r := Execute(context.Background(), Run{Sample: c.id, Target: c.target}, sm, Scripted{}, func(Run) {})
		add("end to end", c.id+" on "+c.target, c.want, r.Status)
	}
	e.Pass = !slices.ContainsFunc(e.Rows, func(r Row) bool { return !r.OK })
	return e
}
