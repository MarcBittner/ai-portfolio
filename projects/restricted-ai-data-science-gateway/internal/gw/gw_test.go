package gw

import (
	"strings"
	"testing"
)

func TestScriptedLanguages(t *testing.T) {
	d := Datasets()["clinic_visits"]
	if !strings.Contains(Scripted(Request{Language: "r"}, d), "group_by(region)") {
		t.Fatal("r draft")
	}
	py := Scripted(Request{Language: "python"}, d)
	if !strings.Contains(py, "groupby") || strings.Contains(py, "patient") {
		t.Fatal("python draft")
	}
}

func TestContextNeverCarriesPIIValues(t *testing.T) {
	for _, d := range Datasets() {
		for _, m := range []string{ModeSchemaOnly, ModeRedacted} {
			ctx, _ := BuildContext(d, m)
			if len(New("").Leaks(d, ctx)) != 0 {
				t.Fatalf("%s %s leaks", d.Name, m)
			}
		}
	}
}
