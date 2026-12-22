package main

import (
	"crypto/hmac"
	"crypto/rand"
	"crypto/sha256"
	"encoding/base64"
	"encoding/json"
	"errors"
	"slices"
	"strings"
	"time"
)

type Actor struct {
	Sub string `json:"sub"`
}

// Claims follows the shape of an RFC 8693 delegation token: sub is who the work is for, act is who does it.
type Claims struct {
	Sub   string   `json:"sub"`
	Act   Actor    `json:"act"`
	Aud   string   `json:"aud"`
	Scope []string `json:"scope"`
	Exp   int64    `json:"exp"`
}

const (
	agentID  = "agent:upgrader"
	ownerID  = "person:campaign-owner"
	tokenTTL = 5 * time.Minute
)

var (
	agentScopes  = []string{"branch:write", "pr:open"}
	deployScopes = []string{"deploy:canary"}
)

type issuer struct{ key []byte }

func newIssuer() issuer {
	k := make([]byte, 32)
	_, _ = rand.Read(k)
	return issuer{k}
}

// exchange trades a person's delegation for a token that reaches one repository and nothing else.
func (is issuer) exchange(repo string, want []string, approved bool, now time.Time) (string, Claims, error) {
	for _, s := range want {
		if !slices.Contains(agentScopes, s) && !slices.Contains(deployScopes, s) {
			return "", Claims{}, errors.New("scope " + s + " is not in the delegation; an agent can never hold it")
		}
		if slices.Contains(deployScopes, s) && !approved {
			return "", Claims{}, errors.New("no deploy token until a person on the owning team has approved the change")
		}
	}
	c := Claims{Sub: ownerID, Act: Actor{agentID}, Aud: "repo:" + repo, Scope: want, Exp: now.Add(tokenTTL).Unix()}
	b, _ := json.Marshal(c)
	body := base64.RawURLEncoding.EncodeToString(b)
	return body + "." + is.sign(body), c, nil
}

func (is issuer) sign(body string) string {
	m := hmac.New(sha256.New, is.key)
	m.Write([]byte(body))
	return base64.RawURLEncoding.EncodeToString(m.Sum(nil))
}

func (is issuer) authorize(tok, scope, repo string, now time.Time) error {
	body, sig, ok := strings.Cut(tok, ".")
	if !ok || !hmac.Equal([]byte(sig), []byte(is.sign(body))) {
		return errors.New("bad signature")
	}
	var c Claims
	b, err := base64.RawURLEncoding.DecodeString(body)
	if err != nil || json.Unmarshal(b, &c) != nil {
		return errors.New("unreadable token")
	}
	switch {
	case now.Unix() >= c.Exp:
		return errors.New("token expired")
	case c.Aud != "repo:"+repo:
		return errors.New("token is for " + c.Aud + ", not repo:" + repo)
	case !slices.Contains(c.Scope, scope):
		return errors.New("token has no " + scope + " scope")
	}
	return nil
}
