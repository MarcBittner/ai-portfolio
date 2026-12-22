package main

import (
	"crypto"
	"crypto/rand"
	"crypto/rsa"
	"crypto/sha256"
	"encoding/base64"
	"encoding/json"
	"errors"
	"fmt"
	"math/big"
	"strings"
	"sync"
	"time"
)

var b64 = base64.RawURLEncoding

type Claims struct {
	Iss   string            `json:"iss"`
	Sub   string            `json:"sub"`
	Aud   string            `json:"aud"`
	Exp   int64             `json:"exp"`
	Iat   int64             `json:"iat"`
	Jti   string            `json:"jti"`
	Scope string            `json:"scope,omitempty"`
	Act   map[string]string `json:"act,omitempty"`
}

func (c Claims) Has(scope string) bool {
	for _, s := range strings.Fields(c.Scope) {
		if s == scope {
			return true
		}
	}
	return false
}

type signingKey struct {
	kid  string
	priv *rsa.PrivateKey
}

type Keys struct {
	mu   sync.RWMutex
	keys []signingKey
	n    int
}

func NewKeys() *Keys {
	k := &Keys{}
	k.Rotate()
	return k
}

// Rotate adds a new signing key and keeps the previous one published until its tokens expire.
func (k *Keys) Rotate() string {
	priv, err := rsa.GenerateKey(rand.Reader, 2048)
	if err != nil {
		panic(err)
	}
	k.mu.Lock()
	defer k.mu.Unlock()
	k.n++
	kid := fmt.Sprintf("kid-%d", k.n)
	k.keys = append(k.keys, signingKey{kid, priv})
	if len(k.keys) > 2 {
		k.keys = k.keys[len(k.keys)-2:]
	}
	return kid
}

func (k *Keys) JWKS() map[string]any {
	k.mu.RLock()
	defer k.mu.RUnlock()
	out := []map[string]string{}
	for _, s := range k.keys {
		out = append(out, map[string]string{
			"kty": "RSA", "use": "sig", "alg": "RS256", "kid": s.kid,
			"n": b64.EncodeToString(s.priv.N.Bytes()),
			"e": b64.EncodeToString(big.NewInt(int64(s.priv.E)).Bytes()),
		})
	}
	return map[string]any{"keys": out}
}

func (k *Keys) public(kid string) *rsa.PublicKey {
	k.mu.RLock()
	defer k.mu.RUnlock()
	for _, s := range k.keys {
		if s.kid == kid {
			return &s.priv.PublicKey
		}
	}
	return nil
}

func (k *Keys) Sign(c Claims) string {
	k.mu.RLock()
	s := k.keys[len(k.keys)-1]
	k.mu.RUnlock()
	h, _ := json.Marshal(map[string]string{"alg": "RS256", "typ": "JWT", "kid": s.kid})
	p, _ := json.Marshal(c)
	in := b64.EncodeToString(h) + "." + b64.EncodeToString(p)
	sum := sha256.Sum256([]byte(in))
	sig, err := rsa.SignPKCS1v15(rand.Reader, s.priv, crypto.SHA256, sum[:])
	if err != nil {
		panic(err)
	}
	return in + "." + b64.EncodeToString(sig)
}

// KeyCache is one node's copy of the issuer's public keys; it refetches only for an unknown kid.
type KeyCache struct {
	mu      sync.Mutex
	keys    map[string]*rsa.PublicKey
	Fetches int
}

func (c *KeyCache) Verify(issuerKeys *Keys, token, issuer, audience string, now time.Time) (Claims, error) {
	var cl Claims
	parts := strings.Split(token, ".")
	if len(parts) != 3 {
		return cl, errors.New("malformed token")
	}
	var hdr struct{ Alg, Kid string }
	hb, err := b64.DecodeString(parts[0])
	if err != nil || json.Unmarshal(hb, &hdr) != nil || hdr.Alg != "RS256" {
		return cl, errors.New("unsupported token header")
	}
	c.mu.Lock()
	pub := c.keys[hdr.Kid]
	if pub == nil {
		if pub = issuerKeys.public(hdr.Kid); pub != nil {
			if c.keys == nil {
				c.keys = map[string]*rsa.PublicKey{}
			}
			c.keys[hdr.Kid] = pub
			c.Fetches++
		}
	}
	c.mu.Unlock()
	if pub == nil {
		return cl, errors.New("unknown signing key")
	}
	sig, err := b64.DecodeString(parts[2])
	if err != nil {
		return cl, errors.New("bad signature encoding")
	}
	sum := sha256.Sum256([]byte(parts[0] + "." + parts[1]))
	if rsa.VerifyPKCS1v15(pub, crypto.SHA256, sum[:], sig) != nil {
		return cl, errors.New("signature does not verify")
	}
	pb, err := b64.DecodeString(parts[1])
	if err != nil || json.Unmarshal(pb, &cl) != nil {
		return cl, errors.New("bad claims")
	}
	switch {
	case cl.Iss != issuer:
		return cl, errors.New("wrong issuer")
	case cl.Aud != audience:
		return cl, errors.New("wrong audience")
	case now.Unix() >= cl.Exp:
		return cl, errors.New("token expired")
	}
	return cl, nil
}
