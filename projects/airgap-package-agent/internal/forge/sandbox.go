package forge

import (
	"errors"
	"os"
	"path/filepath"
	"sort"
)

var writable = map[string]bool{"zarf.yaml": true, "uds-package.yaml": true}

// Sandbox is one run's private directory. The agent can write the two package files and nothing else.
type Sandbox struct {
	Root    string
	Refused []string
}

func NewSandbox(s Sample) (*Sandbox, error) {
	root, err := os.MkdirTemp("", "forge-*")
	if err != nil {
		return nil, err
	}
	for p, c := range s.Files {
		full := filepath.Join(root, filepath.FromSlash(p))
		if err := os.MkdirAll(filepath.Dir(full), 0o700); err != nil {
			return nil, err
		}
		if err := os.WriteFile(full, []byte(c), 0o400); err != nil {
			return nil, err
		}
	}
	return &Sandbox{Root: root}, nil
}

func (s *Sandbox) Write(name, content string) error {
	if !writable[name] {
		s.Refused = append(s.Refused, name)
		return errors.New("write refused")
	}
	return os.WriteFile(filepath.Join(s.Root, name), []byte(content), 0o600)
}

func (s *Sandbox) Read(names ...string) map[string]string {
	out := map[string]string{}
	for _, n := range names {
		if b, err := os.ReadFile(filepath.Join(s.Root, n)); err == nil {
			out[n] = string(b)
		}
	}
	return out
}

func (s *Sandbox) Close() { _ = os.RemoveAll(s.Root) }

func sortedKeys(m map[string]string) []string {
	var k []string
	for n := range m {
		k = append(k, n)
	}
	sort.Strings(k)
	return k
}
