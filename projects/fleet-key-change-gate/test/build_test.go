// Package test runs the finished programs: the real processes, the rules, the manifests and the WebAssembly build.
package test

import (
	"os"
	"os/exec"
	"path/filepath"
	"sync"
	"testing"
)

func root() string { d, _ := filepath.Abs(".."); return d }

func goBuild(t *testing.T, dir, out string, env []string, args ...string) {
	t.Helper()
	cmd := exec.Command("go", append([]string{"build", "-trimpath", "-ldflags", "-s -w", "-o", out}, args...)...)
	cmd.Dir = dir
	cmd.Env = append(os.Environ(), env...)
	if b, err := cmd.CombinedOutput(); err != nil {
		t.Fatalf("go build %v: %v\n%s", args, err, b)
	}
}

var binOnce sync.Once

// programs builds everything into bin/ once. Prometheus takes a few minutes on a cold cache.
func programs(t *testing.T) string {
	t.Helper()
	bin := filepath.Join(root(), "bin", "test")
	binOnce.Do(func() {
		goBuild(t, filepath.Join(root(), "tools"), bin+"/", []string{"CGO_ENABLED=0"}, "-tags", "netgo,remove_all_sd",
			"github.com/prometheus/prometheus/cmd/prometheus", "github.com/prometheus/prometheus/cmd/promtool")
		for _, race := range []string{"gateway", "fleet", "control"} {
			goBuild(t, root(), filepath.Join(bin, race), nil, "-race", "./cmd/"+race)
		}
		goBuild(t, root(), filepath.Join(bin, "keygate"), nil, "./cmd/keygate")
	})
	return bin
}

func run(t *testing.T, name string, args ...string) (string, int) {
	t.Helper()
	cmd := exec.Command(name, args...)
	cmd.Dir = root()
	b, err := cmd.CombinedOutput()
	if _, isExit := err.(*exec.ExitError); err != nil && !isExit {
		t.Fatal(err)
	}
	return string(b), cmd.ProcessState.ExitCode()
}
