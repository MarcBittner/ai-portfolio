package lab

import (
	"context"
	"log"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

var bench *Lab

// The clients are separate programs, so they are built once before the tests call them.
func TestMain(m *testing.M) {
	dir, err := os.MkdirTemp("", "clients")
	if err != nil {
		log.Fatal(err)
	}
	build := exec.Command("go", "build", "-o", dir+string(filepath.Separator), "../../cmd/...")
	build.Stdout, build.Stderr = os.Stdout, os.Stderr
	if err := build.Run(); err != nil {
		log.Fatal(err)
	}
	bench, err = New("../../protos", dir)
	if err != nil {
		log.Fatal(err)
	}
	code := m.Run()
	os.RemoveAll(dir)
	os.Exit(code)
}

func ctx(t *testing.T) context.Context {
	c, cancel := context.WithTimeout(context.Background(), time.Minute)
	t.Cleanup(cancel)
	return c
}

func verdicts(r Result) string {
	var out []string
	for _, team := range r.Teams {
		out = append(out, team.Verdict)
	}
	return strings.Join(out, " ")
}

func teamOf(t *testing.T, r Result, name string) Team {
	t.Helper()
	for _, x := range r.Teams {
		if x.Name == name {
			return x
		}
	}
	t.Fatalf("no team %s", name)
	return Team{}
}

// Order of teams: Billing, Reports, Support, Orders.
func TestEachChangeIsTriedByRealCalls(t *testing.T) {
	cases := []struct {
		change, teams    string
		file, json, wire bool // true: buf breaking flags it
	}{
		{"new_field", "safe safe safe safe", false, false, false},
		{"rename", "safe wrong safe safe", true, true, false},
		{"reuse_number", "wrong wrong safe wrong", true, true, false},
		{"change_type", "wrong stops safe stops", true, true, true},
		{"remove_method", "safe safe stops safe", true, false, false},
	}
	for _, c := range cases {
		t.Run(c.change, func(t *testing.T) {
			r, err := bench.Try(ctx(t), c.change)
			if err != nil {
				t.Fatal(err)
			}
			if got := verdicts(r); got != c.teams {
				t.Errorf("teams: got %q, want %q\n%+v", got, c.teams, r.Teams)
			}
			if got := len(r.Rules[0].Findings) > 0; got != c.file {
				t.Errorf("default rules flag=%v, want %v", got, c.file)
			}
			if got := len(r.Rules[1].Findings) > 0; got != c.json {
				t.Errorf("JSON rules flag=%v, want %v", got, c.json)
			}
			if got := len(r.Rules[2].Findings) > 0; got != c.wire {
				t.Errorf("wire rules flag=%v, want %v", got, c.wire)
			}
			if len(r.Diff) == 0 {
				t.Error("no changed lines")
			}
		})
	}
}

func TestWrongValuesAreTheOnesReallyRead(t *testing.T) {
	r, err := bench.Try(ctx(t), "reuse_number")
	if err != nil {
		t.Fatal(err)
	}
	b := teamOf(t, r, "Billing")
	if b.Now != "speed 1000 Mbps" || b.After != "speed 24900 Mbps" {
		t.Errorf("Billing reads %q then %q", b.Now, b.After)
	}
	r, err = bench.Try(ctx(t), "remove_method")
	if err != nil {
		t.Fatal(err)
	}
	if s := teamOf(t, r, "Support"); !strings.Contains(s.After, "Unimplemented") {
		t.Errorf("Support: %q", s.After)
	}
}

func TestSafeWayLeavesNoTeamBroken(t *testing.T) {
	for change, stages := range map[string]int{"rename": 3, "reuse_number": 1, "change_type": 3, "remove_method": 3} {
		t.Run(change, func(t *testing.T) {
			got, err := bench.Safe(ctx(t), change)
			if err != nil {
				t.Fatal(err)
			}
			if len(got) != stages {
				t.Fatalf("%d stages, want %d", len(got), stages)
			}
			for _, s := range got {
				if v := verdicts(s.Result); v != "safe safe safe safe" {
					t.Errorf("%s: %s %+v", s.Title, v, s.Result.Teams)
				}
			}
		})
	}
	if _, err := bench.Safe(ctx(t), "new_field"); err == nil {
		t.Error("a safe change has no safer way")
	}
}

// Moving first is what makes removal safe: the old programs still break on the final file.
func TestRemovingTooEarlyBreaksAgain(t *testing.T) {
	r, err := bench.try(ctx(t), "rename_removed", false)
	if err != nil {
		t.Fatal(err)
	}
	if verdicts(r) == "safe safe safe safe" {
		t.Error("teams that have not moved should not survive the removal")
	}
}

func TestSameKeyTwiceAtOnceDoesTheWorkOnce(t *testing.T) {
	r, err := bench.Twice(ctx(t))
	if err != nil {
		t.Fatal(err)
	}
	if r.Made != 1 || r.First == "" || r.First != r.Second {
		t.Errorf("made %d connections, answers %q and %q", r.Made, r.First, r.Second)
	}
	if !r.Overlapped {
		t.Error("the second call did not arrive while the first was working")
	}
	if !strings.Contains(r.Other, "AlreadyExists") {
		t.Errorf("same key, other content: %q", r.Other)
	}
}

func TestUnknownChangeIsRefused(t *testing.T) {
	for _, bad := range []string{"", "current", "../current", "rename_beside"} {
		if _, err := bench.Try(ctx(t), bad); err == nil {
			t.Errorf("%q was accepted", bad)
		}
	}
}
