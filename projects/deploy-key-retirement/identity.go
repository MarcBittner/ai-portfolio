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
	"strings"
	"time"
)

type Claims struct {
	Iss string `json:"iss"`
	Aud string `json:"aud"`
	Sub string `json:"sub"`
	Iat int64  `json:"iat"`
	Exp int64  `json:"exp"`
}

var b64 = base64.RawURLEncoding

func sign(k *rsa.PrivateKey, c Claims) string {
	body, _ := json.Marshal(c)
	msg := b64.EncodeToString([]byte(`{"alg":"RS256","typ":"JWT"}`)) + "." + b64.EncodeToString(body)
	h := sha256.Sum256([]byte(msg))
	sig, err := rsa.SignPKCS1v15(rand.Reader, k, crypto.SHA256, h[:])
	if err != nil {
		panic(err)
	}
	return msg + "." + b64.EncodeToString(sig)
}

// Trust is the condition a cloud role places on the pipeline's identity token.
type Trust struct {
	Aud string `json:"audience"`
	Sub string `json:"subject"`
}

func trustFor(p *Pipeline, wildcard bool) Trust {
	t := Trust{Aud: "sts.amazonaws.com", Sub: "repo:" + p.Repo + ":environment:" + p.Env}
	if p.Cloud == "GCP" {
		t.Aud = "https://iam.googleapis.com/" + gcpProvider(p)
	}
	if wildcard {
		t.Sub = "repo:" + org + "/*"
	}
	return t
}

func gcpProvider(p *Pipeline) string {
	return "projects/000000000000/locations/global/workloadIdentityPools/" + p.ID + "/providers/github"
}

// exchange checks a token the way the cloud's token service does: signature before any claim.
func exchange(pub *rsa.PublicKey, t Trust, token string, now time.Time) (Claims, error) {
	var c Claims
	part := strings.Split(token, ".")
	if len(part) != 3 {
		return c, errors.New("not a signed token")
	}
	head, err := b64.DecodeString(part[0])
	if err != nil || !strings.Contains(string(head), `"alg":"RS256"`) {
		return c, errors.New("signature algorithm is not RS256")
	}
	sig, err := b64.DecodeString(part[2])
	if err != nil {
		return c, errors.New("signature does not decode")
	}
	h := sha256.Sum256([]byte(part[0] + "." + part[1]))
	if rsa.VerifyPKCS1v15(pub, crypto.SHA256, h[:], sig) != nil {
		return c, errors.New("signature does not match the issuer's key")
	}
	body, err := b64.DecodeString(part[1])
	if err != nil || json.Unmarshal(body, &c) != nil {
		return c, errors.New("claims do not decode")
	}
	switch {
	case c.Iss != issuer:
		return c, errors.New("issuer is not GitHub Actions")
	case c.Aud != t.Aud:
		return c, errors.New("token was minted for another audience")
	case now.Unix() >= c.Exp:
		return c, fmt.Errorf("token expired %d minutes ago", (now.Unix()-c.Exp)/60)
	case !match(t.Sub, c.Sub):
		return c, fmt.Errorf("subject %q does not match the trust condition %q", c.Sub, t.Sub)
	}
	return c, nil
}

// match is IAM's StringLike with "*" as the only wildcard.
func match(pattern, s string) bool {
	part := strings.Split(pattern, "*")
	if len(part) == 1 {
		return pattern == s
	}
	if !strings.HasPrefix(s, part[0]) {
		return false
	}
	s = s[len(part[0]):]
	for _, mid := range part[1 : len(part)-1] {
		i := strings.Index(s, mid)
		if i < 0 {
			return false
		}
		s = s[i+len(mid):]
	}
	return strings.HasSuffix(s, part[len(part)-1])
}
