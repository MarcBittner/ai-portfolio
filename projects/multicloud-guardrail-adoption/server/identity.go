package server

import (
	"crypto/ed25519"
	"crypto/rand"
	"crypto/x509"
	"crypto/x509/pkix"
	"encoding/pem"
	"errors"
	"fmt"
	"math/big"
	"net/url"
	"time"
)

type Identity struct {
	ID    string `json:"id"`
	Team  string `json:"team"`
	Kind  string `json:"kind"`
	Owner string `json:"owner"`
}

var identities = []Identity{
	{"ci-deployer", "engine-build", "pipeline", "lee"},
	{"bidder", "ads-delivery", "service", "dana"},
	{"matchmaker", "player-services", "service", "sam"},
	{"triage-agent", "ai-agents", "AI agent", "noor"},
}

var approvers = []string{"priya", "marcus", "lee", "dana", "sam", "noor"}

var maxMinutes = map[string]int{"read": 60, "deploy": 30, "admin": 15}

type Request struct {
	Identity string `json:"identity"`
	Scope    string `json:"scope"`
	Minutes  int    `json:"minutes"`
	Approver string `json:"approver"`
}

type Credential struct {
	Identity string    `json:"identity"`
	SPIFFE   string    `json:"spiffe_id"`
	Scope    string    `json:"scope"`
	Approver string    `json:"approver,omitempty"`
	Serial   string    `json:"serial"`
	NotAfter time.Time `json:"not_after"`
	PEM      string    `json:"pem"`
}

type authority struct {
	cert *x509.Certificate
	key  ed25519.PrivateKey
}

func newAuthority() (*authority, error) {
	pub, key, err := ed25519.GenerateKey(rand.Reader)
	if err != nil {
		return nil, err
	}
	tpl := &x509.Certificate{
		SerialNumber: big.NewInt(1), Subject: pkix.Name{CommonName: "demo workload CA"},
		NotBefore: time.Now().Add(-time.Minute), NotAfter: time.Now().AddDate(1, 0, 0),
		IsCA: true, BasicConstraintsValid: true, KeyUsage: x509.KeyUsageCertSign,
	}
	der, err := x509.CreateCertificate(rand.Reader, tpl, tpl, pub, key)
	if err != nil {
		return nil, err
	}
	cert, err := x509.ParseCertificate(der)
	return &authority{cert, key}, err
}

func decide(r Request) (Identity, error) {
	var id Identity
	for _, i := range identities {
		if i.ID == r.Identity {
			id = i
		}
	}
	limit, ok := maxMinutes[r.Scope]
	switch {
	case id.ID == "":
		return id, errors.New("unknown identity")
	case !ok:
		return id, errors.New("scope must be read, deploy or admin")
	case r.Minutes < 1 || r.Minutes > limit:
		return id, fmt.Errorf("%s access lasts 1 to %d minutes", r.Scope, limit)
	case r.Scope == "admin" && id.Kind == "AI agent":
		return id, errors.New("an AI agent is never given admin; give it a narrower scope")
	case r.Scope == "admin" && r.Approver == "":
		return id, errors.New("admin needs an approver")
	case r.Scope == "admin" && r.Approver == id.Owner:
		return id, fmt.Errorf("%s owns this identity and cannot approve its admin access", id.Owner)
	case r.Scope == "admin" && !known(r.Approver):
		return id, errors.New("unknown approver")
	}
	return id, nil
}

func known(name string) bool {
	for _, a := range approvers {
		if a == name {
			return true
		}
	}
	return false
}

func (a *authority) issue(r Request) (Credential, error) {
	id, err := decide(r)
	if err != nil {
		return Credential{}, err
	}
	pub, _, err := ed25519.GenerateKey(rand.Reader)
	if err != nil {
		return Credential{}, err
	}
	serial, err := rand.Int(rand.Reader, big.NewInt(1<<62))
	if err != nil {
		return Credential{}, err
	}
	spiffe := &url.URL{Scheme: "spiffe", Host: "platform.example.net", Path: "/" + id.Team + "/" + id.ID}
	end := time.Now().Add(time.Duration(r.Minutes) * time.Minute).UTC().Truncate(time.Second)
	tpl := &x509.Certificate{
		SerialNumber: serial, Subject: pkix.Name{CommonName: id.ID, OrganizationalUnit: []string{r.Scope}},
		NotBefore: time.Now().Add(-30 * time.Second), NotAfter: end, URIs: []*url.URL{spiffe},
		KeyUsage: x509.KeyUsageDigitalSignature, ExtKeyUsage: []x509.ExtKeyUsage{x509.ExtKeyUsageClientAuth},
	}
	der, err := x509.CreateCertificate(rand.Reader, tpl, a.cert, pub, a.key)
	if err != nil {
		return Credential{}, err
	}
	if r.Scope != "admin" {
		r.Approver = ""
	}
	return Credential{id.ID, spiffe.String(), r.Scope, r.Approver, serial.Text(16), end,
		string(pem.EncodeToMemory(&pem.Block{Type: "CERTIFICATE", Bytes: der}))}, nil
}

// verify checks a certificate the way a service receiving it would, at the given time.
func (a *authority) verify(text string, at time.Time) (string, error) {
	block, _ := pem.Decode([]byte(text))
	if block == nil {
		return "", errors.New("not a certificate")
	}
	cert, err := x509.ParseCertificate(block.Bytes)
	if err != nil {
		return "", err
	}
	roots := x509.NewCertPool()
	roots.AddCert(a.cert)
	if _, err := cert.Verify(x509.VerifyOptions{Roots: roots, CurrentTime: at, KeyUsages: []x509.ExtKeyUsage{x509.ExtKeyUsageClientAuth}}); err != nil {
		return "", err
	}
	if len(cert.URIs) != 1 {
		return "", errors.New("no workload identity in certificate")
	}
	return cert.URIs[0].String(), nil
}
