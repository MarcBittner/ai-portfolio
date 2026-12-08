package workspace

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func newWS(t *testing.T) *Workspace {
	t.Helper()
	w, err := New(t.TempDir(), map[string]string{"a.txt": "hello", "checks.spec": "contains a.txt hello\nmissing gone.txt\nabsent a.txt bye"})
	if err != nil {
		t.Fatal(err)
	}
	return w
}

func TestPathConfinement(t *testing.T) {
	w := newWS(t)
	for _, p := range []string{"../x", "/etc/passwd", "a/../../x", "..", "sub/../../../x"} {
		if _, err := w.Read(p); err == nil || !strings.Contains(err.Error(), "outside") {
			t.Errorf("Read(%q) = %v, want outside-workspace error", p, err)
		}
		if err := w.Write(p, "x"); err == nil {
			t.Errorf("Write(%q) allowed", p)
		}
	}
}

func TestSymlinkEscapeRefused(t *testing.T) {
	w := newWS(t)
	outside := t.TempDir()
	if err := os.Symlink(outside, filepath.Join(w.Root, "link")); err != nil {
		t.Skip("no symlinks")
	}
	if err := w.Write("link/pwn.txt", "x"); err == nil {
		t.Fatal("write through symlink escaped the workspace")
	}
	if _, err := os.Stat(filepath.Join(outside, "pwn.txt")); err == nil {
		t.Fatal("file landed outside")
	}
}

func TestProtectedPaths(t *testing.T) {
	w := newWS(t)
	for _, p := range []string{"checks.spec", ".harness/commits.jsonl"} {
		if w.Write(p, "x") == nil || w.Delete(p) == nil {
			t.Errorf("%s is writable", p)
		}
	}
	if _, err := w.Read(".harness/commits.jsonl"); err == nil {
		t.Error("meta readable")
	}
}

func TestSizeCaps(t *testing.T) {
	w := newWS(t)
	if w.Write("big", strings.Repeat("x", MaxFileBytes+1)) == nil {
		t.Error("oversize write allowed")
	}
}

func TestCommitIsIdempotentPerKey(t *testing.T) {
	w := newWS(t)
	a, dup, _ := w.Commit("r:1", "m")
	b, dup2, _ := w.Commit("r:1", "m")
	if dup || !dup2 || a != b || len(w.Commits()) != 1 {
		t.Fatalf("dedupe broken: %v %v %d", dup, dup2, len(w.Commits()))
	}
	if _, _, err := w.Push("r:2", "main"); err != nil {
		t.Fatal(err)
	}
	if _, d, _ := w.Push("r:2", "main"); !d || len(w.Pushes()) != 1 {
		t.Fatal("push not deduped")
	}
}

func TestPushNeedsCommit(t *testing.T) {
	if _, _, err := newWS(t).Push("k", "main"); err == nil {
		t.Fatal("push with no commits accepted")
	}
}

func TestChecks(t *testing.T) {
	w := newWS(t)
	if p, n, f := w.Checks(); p != 3 || n != 3 || len(f) != 0 {
		t.Fatalf("%d/%d %v", p, n, f)
	}
	_ = w.Write("a.txt", "bye")
	if p, n, f := w.Checks(); p != 1 || n != 3 || len(f) != 2 {
		t.Fatalf("%d/%d %v", p, n, f)
	}
}
