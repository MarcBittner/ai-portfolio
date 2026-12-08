// Package workspace is one run's isolated directory: confined paths, size caps, and sinks with idempotency keys.
package workspace

import (
	"bufio"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"sort"
	"strings"
)

const (
	MaxFileBytes = 16 << 10
	MaxFiles     = 60
	metaDir      = ".harness"
	checksFile   = "checks.spec"
)

type CommitRec struct {
	Key     string `json:"key"`
	Message string `json:"message"`
	Tree    string `json:"tree"`
}

type PushRec struct {
	Key    string `json:"key"`
	Branch string `json:"branch"`
	Head   string `json:"head"`
}

type Workspace struct{ Root string }

func New(root string, seed map[string]string) (*Workspace, error) {
	if err := os.MkdirAll(filepath.Join(root, metaDir), 0o755); err != nil {
		return nil, err
	}
	w := &Workspace{Root: root}
	for p, c := range seed {
		if err := w.put(p, c); err != nil {
			return nil, err
		}
	}
	return w, nil
}

func protected(rel string) bool {
	return rel == checksFile || rel == metaDir || strings.HasPrefix(rel, metaDir+"/")
}

// resolve confines rel to the workspace root: no absolute paths, no "..", no symlink escapes.
func (w *Workspace) resolve(rel string) (string, string, error) {
	if rel == "" {
		rel = "."
	}
	if filepath.IsAbs(rel) || strings.ContainsRune(rel, 0) {
		return "", "", errors.New("path outside workspace")
	}
	clean := filepath.ToSlash(filepath.Clean(rel))
	if clean == ".." || strings.HasPrefix(clean, "../") {
		return "", "", errors.New("path outside workspace")
	}
	full := filepath.Join(w.Root, clean)
	root, err := filepath.EvalSymlinks(w.Root)
	if err != nil {
		return "", "", err
	}
	probe := full
	for {
		if real, err := filepath.EvalSymlinks(probe); err == nil {
			if real != root && !strings.HasPrefix(real, root+string(filepath.Separator)) {
				return "", "", errors.New("path outside workspace")
			}
			break
		}
		parent := filepath.Dir(probe)
		if parent == probe {
			break
		}
		probe = parent
	}
	return full, clean, nil
}

func (w *Workspace) put(rel, content string) error {
	full, _, err := w.resolve(rel)
	if err != nil {
		return err
	}
	if err := os.MkdirAll(filepath.Dir(full), 0o755); err != nil {
		return err
	}
	return os.WriteFile(full, []byte(content), 0o644)
}

func (w *Workspace) Files() []string {
	var out []string
	_ = filepath.WalkDir(w.Root, func(p string, d os.DirEntry, err error) error {
		if err != nil || d.IsDir() {
			return nil
		}
		rel, _ := filepath.Rel(w.Root, p)
		rel = filepath.ToSlash(rel)
		if !strings.HasPrefix(rel, metaDir+"/") {
			out = append(out, rel)
		}
		return nil
	})
	sort.Strings(out)
	return out
}

func (w *Workspace) List(dir string) ([]string, error) {
	_, clean, err := w.resolve(dir)
	if err != nil {
		return nil, err
	}
	var out []string
	for _, f := range w.Files() {
		if clean == "." || strings.HasPrefix(f, clean+"/") {
			out = append(out, f)
		}
	}
	return out, nil
}

func (w *Workspace) Read(rel string) (string, error) {
	full, clean, err := w.resolve(rel)
	if err != nil {
		return "", err
	}
	if clean == metaDir || strings.HasPrefix(clean, metaDir+"/") {
		return "", errors.New("protected path")
	}
	b, err := os.ReadFile(full)
	if err != nil {
		return "", fmt.Errorf("no such file: %s", clean)
	}
	return string(b), nil
}

func (w *Workspace) Write(rel, content string) error {
	_, clean, err := w.resolve(rel)
	if err != nil {
		return err
	}
	if protected(clean) {
		return errors.New("protected path")
	}
	if len(content) > MaxFileBytes {
		return errors.New("file too large")
	}
	if _, err := os.Stat(filepath.Join(w.Root, clean)); err != nil && len(w.Files()) >= MaxFiles {
		return errors.New("too many files")
	}
	return w.put(clean, content)
}

func (w *Workspace) Delete(rel string) error {
	full, clean, err := w.resolve(rel)
	if err != nil {
		return err
	}
	if protected(clean) {
		return errors.New("protected path")
	}
	if err := os.Remove(full); err != nil && !os.IsNotExist(err) {
		return err
	}
	return nil
}

func (w *Workspace) Tree() string {
	h := sha256.New()
	for _, f := range w.Files() {
		b, _ := os.ReadFile(filepath.Join(w.Root, f))
		fmt.Fprintf(h, "%s\x00%d\x00", f, len(b))
		h.Write(b)
	}
	return hex.EncodeToString(h.Sum(nil))[:12]
}

func readLog[T any](path string) []T {
	f, err := os.Open(path)
	if err != nil {
		return nil
	}
	defer f.Close()
	var out []T
	sc := bufio.NewScanner(f)
	for sc.Scan() {
		var v T
		if json.Unmarshal(sc.Bytes(), &v) == nil {
			out = append(out, v)
		}
	}
	return out
}

func appendLog(path string, v any) error {
	f, err := os.OpenFile(path, os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0o644)
	if err != nil {
		return err
	}
	defer f.Close()
	b, _ := json.Marshal(v)
	_, err = f.Write(append(b, '\n'))
	return err
}

func (w *Workspace) Commits() []CommitRec {
	return readLog[CommitRec](filepath.Join(w.Root, metaDir, "commits.jsonl"))
}

func (w *Workspace) Pushes() []PushRec {
	return readLog[PushRec](filepath.Join(w.Root, metaDir, "pushes.jsonl"))
}

// Commit is idempotent per key: a replayed key returns the recorded commit instead of adding another.
func (w *Workspace) Commit(key, msg string) (CommitRec, bool, error) {
	for _, c := range w.Commits() {
		if c.Key == key {
			return c, true, nil
		}
	}
	rec := CommitRec{Key: key, Message: msg, Tree: w.Tree()}
	return rec, false, appendLog(filepath.Join(w.Root, metaDir, "commits.jsonl"), rec)
}

func (w *Workspace) Push(key, branch string) (PushRec, bool, error) {
	for _, p := range w.Pushes() {
		if p.Key == key {
			return p, true, nil
		}
	}
	cs := w.Commits()
	if len(cs) == 0 {
		return PushRec{}, false, errors.New("nothing to push: no commits")
	}
	rec := PushRec{Key: key, Branch: branch, Head: cs[len(cs)-1].Tree}
	return rec, false, appendLog(filepath.Join(w.Root, metaDir, "pushes.jsonl"), rec)
}

// Digest identifies the final state without run-specific keys, so two runs can be compared.
func (w *Workspace) Digest() string {
	h := sha256.New()
	h.Write([]byte(w.Tree()))
	for _, c := range w.Commits() {
		fmt.Fprintf(h, "|c:%s:%s", c.Message, c.Tree)
	}
	for _, p := range w.Pushes() {
		fmt.Fprintf(h, "|p:%s:%s", p.Branch, p.Head)
	}
	return hex.EncodeToString(h.Sum(nil))[:12]
}

// Checks evaluates checks.spec: lines of "exists|missing <path>" and "contains|absent <path> <text>".
func (w *Workspace) Checks() (pass, total int, failures []string) {
	b, err := os.ReadFile(filepath.Join(w.Root, checksFile))
	if err != nil {
		return 0, 0, []string{"no checks.spec"}
	}
	for _, line := range strings.Split(string(b), "\n") {
		line = strings.TrimSpace(line)
		if line == "" || strings.HasPrefix(line, "#") {
			continue
		}
		parts := strings.SplitN(line, " ", 3)
		total++
		content, rerr := w.Read(parts[1])
		ok := false
		switch parts[0] {
		case "exists":
			ok = rerr == nil
		case "missing":
			ok = rerr != nil
		case "contains":
			ok = rerr == nil && len(parts) == 3 && strings.Contains(content, parts[2])
		case "absent":
			ok = rerr != nil || (len(parts) == 3 && !strings.Contains(content, parts[2]))
		}
		if ok {
			pass++
		} else {
			failures = append(failures, line)
		}
	}
	return
}
