package main

import (
	"crypto/ed25519"
	"crypto/sha256"
	"encoding/hex"
	"strings"
)

// The build key is derived from a constant so the demo is reproducible; a real builder's private key never reaches the verifier.
var buildKey = ed25519.NewKeyFromSeed(seed("invented-trusted-builder"))
var rogueKey = ed25519.NewKeyFromSeed(seed("invented-rogue-builder"))

func seed(s string) []byte { h := sha256.Sum256([]byte(s)); return h[:] }

func digestOf(s string) string {
	h := sha256.Sum256([]byte(s))
	return "sha256:" + hex.EncodeToString(h[:])
}

type attestation struct {
	Repo, Tag, Digest string
	Signature         []byte
}

func sign(key ed25519.PrivateKey, repo, tag, content string) attestation {
	d := digestOf(content)
	return attestation{repo, tag, d, ed25519.Sign(key, []byte(repo+"@"+d))}
}

var registry = []attestation{
	sign(buildKey, "registry.example/vision/trainer", "2.4", "trainer-2.4"),
	sign(buildKey, "registry.example/speech/serve", "1.9", "serve-1.9"),
	sign(buildKey, "registry.example/platform/exporter", "0.7", "exporter-0.7"),
	sign(rogueKey, "registry.example/vision/notebook", "latest", "notebook-laptop-build"),
}

func splitImage(img string) (repo, tag, digest string) {
	if i := strings.Index(img, "@"); i >= 0 {
		repo, digest = img[:i], img[i+1:]
	} else {
		repo = img
	}
	if i := strings.LastIndex(repo, ":"); i > strings.LastIndex(repo, "/") {
		repo, tag = repo[:i], repo[i+1:]
	}
	return
}

func trusted(a attestation, repo string) bool {
	return ed25519.Verify(buildKey.Public().(ed25519.PublicKey), []byte(repo+"@"+a.Digest), a.Signature)
}

// resolve returns the digest a tag points to, only if the trusted builder signed it for this repository.
func resolve(repo, tag string) (string, bool) {
	for _, a := range registry {
		if a.Repo == repo && a.Tag == tag && trusted(a, repo) {
			return a.Digest, true
		}
	}
	return "", false
}

// provenance reports why repo@digest is not acceptable, or "" when it is.
func provenance(repo, digest string) string {
	for _, a := range registry {
		if a.Digest != digest {
			continue
		}
		if trusted(a, repo) {
			return ""
		}
		if a.Repo == repo {
			return "signed, but not by the trusted builder"
		}
		return "the signature belongs to " + a.Repo + ", not this repository"
	}
	return "no signed provenance for this digest"
}
