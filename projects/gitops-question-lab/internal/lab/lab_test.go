package lab

import (
	"strings"
	"testing"
)

func run(t *testing.T, id, git, app string) Result {
	t.Helper()
	r, err := Run(id, git, app)
	if err != nil {
		t.Fatalf("%s: %v", id, err)
	}
	return r
}

func TestEveryQuestionFailsAsAskedAndPassesFixed(t *testing.T) {
	for _, l := range Lessons() {
		if r := run(t, l.ID, l.Git, l.App); r.Passed {
			t.Errorf("%s passes before any fix: %+v", l.ID, r)
		}
		if r := run(t, l.ID, l.FixGit, l.FixApp); !r.Passed {
			t.Errorf("%s fix does not pass: %+v", l.ID, r)
		}
	}
}

func TestIgnoreDifferencesAloneDoesNotKeepReplicas(t *testing.T) {
	l, _ := Find("autoscaler")
	r := run(t, l.ID, l.Git, strings.Replace(l.FixApp, "    syncOptions:\n      - RespectIgnoreDifferences=true\n", "", 1))
	if r.Passed || r.Sync != "Synced" || !strings.Contains(r.Rows[0].Cluster, "replicas 2") {
		t.Fatalf("want Synced but scaled back to 2, got %+v", r)
	}
}

func TestRemovingReplicasFromGitAlsoFixesAutoscaling(t *testing.T) {
	l, _ := Find("autoscaler")
	if r := run(t, l.ID, deployment("checkout", "shop/checkout:1.8.0", ""), l.App); !r.Passed {
		t.Fatalf("%+v", r)
	}
}

func TestSyncWaveAlsoOrdersMigration(t *testing.T) {
	l, _ := Find("migration")
	git := migrationGit("  annotations:\n    argocd.argoproj.io/sync-wave: \"-1\"\n")
	if r := run(t, l.ID, git, l.App); !r.Passed {
		t.Fatalf("%+v", r)
	}
}

func TestMisspelledKeyIsReported(t *testing.T) {
	l, _ := Find("selfheal")
	_, err := Run(l.ID, l.Git, strings.Replace(l.FixApp, "selfHeal", "selfheal", 1))
	if err == nil || !strings.Contains(err.Error(), "selfheal") {
		t.Fatalf("got %v", err)
	}
}

func TestBadInputIsAnErrorNotACrash(t *testing.T) {
	l, _ := Find("autoscaler")
	for _, git := range []string{"", "kind: [", "kind: Deployment", "- a\n- b", l.Git + "---\n" + l.Git} {
		if _, err := Run(l.ID, git, l.App); err == nil {
			t.Errorf("accepted %q", git)
		}
	}
	other := "kind: ConfigMap\nmetadata:\n  name: x\nspec: 3\n"
	for _, lesson := range Lessons() {
		if r := run(t, lesson.ID, other, lesson.FixApp); r.Passed && lesson.ID != "prune" {
			t.Errorf("%s passes without its workload", lesson.ID)
		}
	}
}

func TestTutorialOnlyForAPassingFix(t *testing.T) {
	l, _ := Find("prune")
	if _, err := Tutorial(l.ID, l.Git, l.App); err == nil {
		t.Fatal("published an unfixed tutorial")
	}
	md, err := Tutorial(l.ID, l.FixGit, l.FixApp)
	if err != nil {
		t.Fatal(err)
	}
	for _, want := range []string{"keeps running: pruning is off", "prune: true", "Synced, Healthy"} {
		if !strings.Contains(md, want) {
			t.Errorf("tutorial is missing %q:\n%s", want, md)
		}
	}
}

func TestDigestOrdersByReports(t *testing.T) {
	md, err := Digest(SeedFeedback)
	if err != nil {
		t.Fatal(err)
	}
	if strings.Index(md, "Autoscaling") > strings.Index(md, "Pruning") {
		t.Fatal(md)
	}
	if _, err := Digest([]Feedback{{Lesson: "prune", Note: "  "}}); err == nil {
		t.Fatal("accepted an empty note")
	}
}
