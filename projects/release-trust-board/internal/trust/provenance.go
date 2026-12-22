package trust

import (
	"crypto/ed25519"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
)

type Statement struct {
	Release string `json:"release"`
	Version string `json:"version"`
	Commit  string `json:"commit"`
	Builder string `json:"builder"`
	Digest  string `json:"digest"`
}

type Attestation struct {
	Statement Statement
	Signature []byte
}

type Signer struct {
	priv ed25519.PrivateKey
	Pub  ed25519.PublicKey
}

func NewSigner() (Signer, error) {
	pub, priv, err := ed25519.GenerateKey(nil)
	return Signer{priv: priv, Pub: pub}, err
}

func Artifact(r Release) []byte {
	b, _ := json.Marshal(struct {
		ID, Version, Commit string
		Components          []Component
	}{r.ID, r.Version, r.Commit, r.Components})
	return b
}

func Digest(b []byte) string {
	s := sha256.Sum256(b)
	return "sha256:" + hex.EncodeToString(s[:])
}

func (s Signer) Attest(r Release, builder string) Attestation {
	st := Statement{Release: r.ID, Version: r.Version, Commit: r.Commit, Builder: builder, Digest: Digest(Artifact(r))}
	b, _ := json.Marshal(st)
	return Attestation{Statement: st, Signature: ed25519.Sign(s.priv, b)}
}

// Verify returns the reasons the artifact cannot be trusted, empty when it can.
func Verify(pub ed25519.PublicKey, a Attestation, artifact []byte) []string {
	var out []string
	b, _ := json.Marshal(a.Statement)
	if !ed25519.Verify(pub, b, a.Signature) {
		out = append(out, "The signature does not match the build record.")
	}
	if got := Digest(artifact); got != a.Statement.Digest {
		out = append(out, fmt.Sprintf("The file about to ship (%.19s) is not the file that was built (%.19s).", got, a.Statement.Digest))
	}
	if a.Statement.Builder != TrustedBuilder {
		out = append(out, fmt.Sprintf("It was built on %q, not on the trusted release builder.", a.Statement.Builder))
	}
	return out
}

func Fingerprint(tools []Tool) string {
	h := sha256.New()
	for _, t := range tools {
		fmt.Fprintf(h, "%q %q %t\n", t.Name, t.Description, t.Writes)
	}
	return "sha256:" + hex.EncodeToString(h.Sum(nil))
}
