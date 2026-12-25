// Command realcheck runs every solution of the samples, and a set of awkward cases, on a real cluster and compares each
// verdict with the model. It creates and deletes namespaces, so point KUBECTL at a throwaway cluster.
package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"slices"
	"strings"
	"sync"
	"time"

	"graderaudit/internal/audit"
	"graderaudit/samples"
)

type report struct {
	mu          sync.Mutex
	Version     string   `json:"version"`
	Date        string   `json:"date"`
	Solutions   int      `json:"solutions"`
	Verdicts    int      `json:"verdicts"`
	Differences []string `json:"differences"`
}

func shell(line, stdin string) (string, int) {
	kubectl := os.Getenv("KUBECTL")
	if kubectl == "" {
		kubectl = "command kubectl"
	}
	cmd := exec.Command("sh", "-c", "kubectl() { "+kubectl+` "$@"; }; `+line)
	cmd.Stdin = strings.NewReader(stdin)
	var out bytes.Buffer
	cmd.Stdout = &out
	err := cmd.Run()
	if err != nil && cmd.ProcessState == nil {
		panic(err)
	}
	return strings.TrimSpace(out.String()), cmd.ProcessState.ExitCode()
}

func apply(yaml string) {
	if strings.TrimSpace(yaml) == "" {
		return
	}
	if out, code := shell("kubectl apply -f - 2>&1", yaml); code != 0 {
		fmt.Println("apply:", out)
	}
}

func passes(c audit.Check) (bool, string) {
	out, code := shell(c.Run+" 2>/dev/null </dev/null", "")
	want := 0
	if c.Exit != nil {
		want = *c.Exit
	}
	ok := code == want && (c.Expect == nil || out == *c.Expect) && strings.Contains(out, c.Contains)
	return ok, fmt.Sprintf("exit %d %s", code, out)
}

func settle(names []string) {
	time.Sleep(2 * time.Second)
	for _, n := range names {
		p := strings.Split(n, "/")
		shell(fmt.Sprintf("kubectl rollout status deployment/%s -n %s --timeout=15s", p[2], p[0]), "")
	}
	time.Sleep(time.Second)
}

func deployments(yaml string) []string {
	var out []string
	for _, k := range audit.Names(yaml) {
		if strings.Contains(k, "/deployment/") {
			out = append(out, k)
		}
	}
	return out
}

func (r *report) compare(where, what string, model, real bool, got string) {
	r.mu.Lock()
	defer r.mu.Unlock()
	r.Verdicts++
	if model != real {
		r.Differences = append(r.Differences, fmt.Sprintf("%s: %s: model %v, cluster %v (%s)", where, what, model, real, got))
	}
}

// remove deletes what a solution added and the deployments it changed, so the next one meets a fresh start state.
// Other objects of the start state are only applied again: a Service made anew gets another address, and DNS remembers the old one.
func remove(yaml, keep string) {
	start := audit.Names(keep)
	for _, k := range audit.Names(yaml) {
		if slices.Contains(start, k) && !strings.Contains(k, "/deployment/") {
			continue
		}
		p := strings.Split(k, "/")
		shell(fmt.Sprintf("kubectl delete %s %s -n %s --ignore-not-found --wait=true --cascade=foreground --grace-period=1", p[1], p[2], p[0]), "")
	}
}

func (r *report) solution(t audit.Task, s audit.Solution, checks []audit.Check, goals [][]audit.Check) {
	where := t.ID + " / " + s.Name
	fmt.Println(where)
	apply(t.Start)
	settle(deployments(t.Start))
	apply(s.YAML)
	if s.Kind == "reference" {
		early := true
		for _, c := range checks {
			ok, _ := passes(c)
			early = early && ok
		}
		r.compare(where, "grader run at once", s.Early, early, "")
	}
	settle(deployments(s.YAML))
	for i, c := range checks {
		ok, got := passes(c)
		r.compare(where, "check "+c.Name, s.Checks[i].Pass, ok, got)
	}
	for i, g := range goals {
		all, last := true, ""
		for _, c := range g {
			ok, got := passes(c)
			all, last = all && ok, got
		}
		r.compare(where, "goal "+s.Goals[i].Name, s.Goals[i].Met, all, last)
	}
	r.mu.Lock()
	r.Solutions++
	r.mu.Unlock()
	remove(s.YAML, t.Start)
}

func (r *report) task(t audit.Task, pick func(audit.Solution) bool) {
	result := audit.Audit(t)
	if result.Problem != nil {
		panic(t.ID + ": " + result.Problem.Where + ": " + result.Problem.Message)
	}
	checks, err := audit.Checks(t.Grader)
	if err != nil {
		panic(err)
	}
	goals, err := audit.GoalChecks(t.Goals)
	if err != nil {
		panic(err)
	}
	for _, s := range result.Solutions {
		if pick(s) {
			r.solution(t, s, checks, goals)
		}
	}
}

func (r *report) rules(only string) {
	dir := "internal/audit/testdata/rules/"
	read := func(p string) string {
		b, err := os.ReadFile(p)
		if err != nil {
			panic(err)
		}
		return string(b)
	}
	files, _ := filepath.Glob(dir + "solutions/*.yaml")
	for _, f := range files {
		id := strings.TrimSuffix(filepath.Base(f), ".yaml")
		if only != "" && only != "rules" && only != id {
			continue
		}
		t := audit.Task{ID: "rules " + id, Start: read(dir + "start.yaml"), Goals: read(dir + "goals.yaml"), Grader: read(dir + "grader.yaml"), Reference: read(f)}
		r.task(t, func(s audit.Solution) bool { return s.Kind == "reference" })
	}
}

func main() {
	r := &report{Date: time.Now().UTC().Format("2006-01-02"), Differences: []string{}}
	version, _ := shell("kubectl version -o json", "")
	var v struct {
		ServerVersion struct {
			GitVersion string `json:"gitVersion"`
		} `json:"serverVersion"`
	}
	if err := json.Unmarshal([]byte(version), &v); err != nil {
		panic("no cluster answers: " + version)
	}
	r.Version, _, _ = strings.Cut(v.ServerVersion.GitVersion, "+")
	only := ""
	if len(os.Args) > 1 {
		only = os.Args[1]
	}
	var all sync.WaitGroup
	background := func(f func()) {
		all.Add(1)
		go func() {
			defer all.Done()
			f()
		}()
	}
	// The first two samples share a namespace, so they run one after the other.
	for _, ids := range [][]string{{"database-access", "shop-front"}, {"report-worker"}} {
		background(func() {
			for _, t := range samples.All() {
				if slices.Contains(ids, t.ID) && (only == "" || only == t.ID) {
					r.task(t, func(audit.Solution) bool { return true })
					remove(t.Start, "")
				}
			}
		})
	}
	background(func() { r.rules(only) })
	all.Wait()
	b, _ := json.MarshalIndent(r, "", "  ")
	fmt.Println(string(b))
	if only == "" {
		if err := os.WriteFile("src/graderaudit/web/cluster-check.json", append(b, '\n'), 0o644); err != nil {
			panic(err)
		}
	}
	if len(r.Differences) > 0 {
		os.Exit(1)
	}
}
