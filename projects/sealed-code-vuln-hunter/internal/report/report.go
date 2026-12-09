// Package report emits confirmed findings as OSV records, deduplicated and signed.
package report

import (
	"crypto/ed25519"
	"crypto/rand"
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"time"

	"hunter/internal/hunt"
)

type Record struct {
	SchemaVersion    string            `json:"schema_version"`
	ID               string            `json:"id"`
	Modified         string            `json:"modified"`
	Summary          string            `json:"summary"`
	Details          string            `json:"details"`
	DatabaseSpecific map[string]string `json:"database_specific"`
}

// Fingerprint identifies the same bug across runs even when the payload or layout differs.
func Fingerprint(f hunt.Finding) string {
	h := sha256.Sum256([]byte(f.Class + "|" + f.File + "|" + f.Func + "|" + f.CodeHash))
	return hex.EncodeToString(h[:6])
}

func Build(findings []hunt.Finding) []Record {
	seen := map[string]bool{}
	out := []Record{}
	for _, f := range findings {
		fp := Fingerprint(f)
		if f.Verdict != "confirmed" || seen[fp] {
			continue
		}
		seen[fp] = true
		out = append(out, Record{
			SchemaVersion: "1.6.0", ID: "LOCAL-" + fp, Modified: time.Now().UTC().Format(time.RFC3339),
			Summary: f.Summary, Details: "Reproduced in " + f.File + " " + f.Func + ". Fix: " + f.Fix,
			DatabaseSpecific: map[string]string{"class": f.Class, "proof_input": f.Input, "proved_by": f.ProvedBy, "fix_check": f.FixCheck},
		})
	}
	return out
}

type Signer struct {
	priv ed25519.PrivateKey
	Pub  ed25519.PublicKey
}

func NewSigner() *Signer {
	pub, priv, err := ed25519.GenerateKey(rand.Reader)
	if err != nil {
		panic(err)
	}
	return &Signer{priv, pub}
}

func (s *Signer) Sign(records []Record) (document, signature string) {
	b, _ := json.MarshalIndent(records, "", "  ")
	return string(b), base64.StdEncoding.EncodeToString(ed25519.Sign(s.priv, b))
}

func (s *Signer) Verify(document, signature string) bool {
	sig, err := base64.StdEncoding.DecodeString(signature)
	return err == nil && ed25519.Verify(s.Pub, []byte(document), sig)
}
