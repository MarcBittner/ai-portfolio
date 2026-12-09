package vault

import (
	"bytes"
	"errors"
	"testing"
)

func TestSealRotateShred(t *testing.T) {
	k := NewKMS()
	s := Seal(k, "j1", map[string][]byte{"a.go": []byte("secret source")})
	if bytes.Contains(s.Files["a.go"], []byte("secret")) {
		t.Fatal("plaintext at rest")
	}
	cap1 := Capability{"hunter", "j1"}
	for _, c := range []Capability{{"operator", "j1"}, {"hunter", "j2"}} {
		if _, err := s.Open(k, c, "a.go"); !errors.Is(err, ErrDenied) {
			t.Fatalf("%v: %v", c, err)
		}
	}
	before := bytes.Clone(s.Files["a.go"])
	k.Rotate()
	if err := s.Rewrap(k); err != nil || s.Version != 2 || !bytes.Equal(before, s.Files["a.go"]) {
		t.Fatal("rewrap", err, s.Version)
	}
	if b, err := s.Open(k, cap1, "a.go"); err != nil || string(b) != "secret source" {
		t.Fatal(err)
	}
	moved := &Sealed{Job: "j2", Wrapped: s.Wrapped, Version: s.Version, Files: s.Files}
	if _, err := moved.Open(k, Capability{"hunter", "j2"}, "a.go"); err == nil {
		t.Fatal("ciphertext usable under another job")
	}
	s.Shred()
	if _, err := s.Open(k, cap1, "a.go"); !errors.Is(err, ErrShredded) {
		t.Fatal(err)
	}
}
