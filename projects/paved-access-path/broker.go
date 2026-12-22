package main

import (
	"crypto/rand"
	"crypto/sha256"
	"crypto/x509"
	"encoding/base32"
	"encoding/hex"
	"errors"
	"fmt"
	"strings"
	"sync"
	"time"
)

type Resource struct {
	ID       string        `json:"id"`
	Label    string        `json:"label"`
	Kind     string        `json:"kind"`
	Owner    string        `json:"owner"`
	MaxTTL   time.Duration `json:"-"`
	MaxMin   int           `json:"maxMinutes"`
	Approval bool          `json:"needsApproval"`
}

type Engineer struct {
	Name   string `json:"name"`
	Team   string `json:"team"`
	OnCall bool   `json:"onCall"`
}

var engineers = []Engineer{
	{"maya", "checkout", true},
	{"theo", "checkout", false},
	{"priya", "dispatch", false},
}

var resources = []Resource{
	{ID: "orders-db-read", Label: "Orders database, read only", Kind: "database", Owner: "checkout", MaxMin: 60},
	{ID: "orders-db-write", Label: "Orders database, write", Kind: "database", Owner: "checkout", MaxMin: 30, Approval: true},
	{ID: "dispatch-cluster", Label: "Dispatch Kubernetes cluster", Kind: "certificate", Owner: "dispatch", MaxMin: 45},
}

type Lease struct {
	ID       string    `json:"id"`
	Engineer string    `json:"engineer"`
	Resource string    `json:"resource"`
	Reason   string    `json:"reason"`
	State    string    `json:"state"`
	Minutes  int       `json:"minutes"`
	Approver string    `json:"approver,omitempty"`
	Secret   string    `json:"credential,omitempty"`
	Expires  time.Time `json:"expires"`
	cert     *x509.Certificate
}

type Entry struct {
	N      int    `json:"n"`
	At     string `json:"at"`
	Actor  string `json:"actor"`
	Action string `json:"action"`
	Detail string `json:"detail"`
	OK     bool   `json:"ok"`
	Hash   string `json:"hash"`
}

// Denial is a refusal the caller can act on: which rule, and what to do instead.
type Denial struct{ Rule, Fix string }

func (d *Denial) Error() string { return d.Rule + ". " + d.Fix }

type Broker struct {
	mu       sync.Mutex
	ca       *authority
	skew     time.Duration
	clock    func() time.Time
	leases   []*Lease
	log      []Entry
	services []*Service
}

func NewBroker(clock func() time.Time) *Broker {
	b := &Broker{clock: clock}
	b.Reset()
	return b
}

func (b *Broker) Reset() {
	b.mu.Lock()
	defer b.mu.Unlock()
	b.skew = 0
	b.ca = newAuthority(b.clock())
	b.leases, b.log = nil, nil
	b.services = seedServices()
}

func (b *Broker) now() time.Time { return b.clock().Add(b.skew) }

func (b *Broker) Skip(d time.Duration) {
	b.mu.Lock()
	defer b.mu.Unlock()
	b.skew += d
	b.record("demo", "clock", fmt.Sprintf("skipped %d minutes", int(d.Minutes())), true)
}

func chain(prev string, e Entry) string {
	sum := sha256.Sum256([]byte(fmt.Sprintf("%s|%d|%s|%s|%s|%s|%t", prev, e.N, e.At, e.Actor, e.Action, e.Detail, e.OK)))
	return hex.EncodeToString(sum[:])[:16]
}

func (b *Broker) record(actor, action, detail string, ok bool) {
	prev := ""
	if len(b.log) > 0 {
		prev = b.log[len(b.log)-1].Hash
	}
	e := Entry{N: len(b.log) + 1, At: b.now().UTC().Format("15:04:05"), Actor: actor, Action: action, Detail: detail, OK: ok}
	e.Hash = chain(prev, e)
	b.log = append(b.log, e)
}

func verifyLog(log []Entry) int {
	prev := ""
	for _, e := range log {
		if chain(prev, e) != e.Hash {
			return e.N
		}
		prev = e.Hash
	}
	return 0
}

func findEngineer(name string) (Engineer, bool) {
	for _, e := range engineers {
		if e.Name == name {
			return e, true
		}
	}
	return Engineer{}, false
}

func findResource(id string) (Resource, bool) {
	for _, r := range resources {
		if r.ID == id {
			return r, true
		}
	}
	return Resource{}, false
}

var errUnknown = errors.New("unknown engineer, resource or lease")

const maxLeases = 200

// Request grants at once when policy allows; only approval-gated resources wait for a person.
func (b *Broker) Request(who, resource, reason string, minutes int) (*Lease, error) {
	b.mu.Lock()
	defer b.mu.Unlock()
	eng, ok1 := findEngineer(who)
	res, ok2 := findResource(resource)
	if !ok1 || !ok2 {
		return nil, errUnknown
	}
	deny := func(rule, fix string) (*Lease, error) {
		b.record(who, "request refused", resource+": "+rule, false)
		return nil, &Denial{rule, fix}
	}
	reason = strings.TrimSpace(reason)
	if len(reason) > 120 {
		reason = reason[:120]
	}
	if reason == "" {
		return deny("A reason is required", "Type a ticket number or a short sentence")
	}
	if eng.Team != res.Owner {
		return deny(eng.Name+" is on "+eng.Team+" and "+res.ID+" belongs to "+res.Owner, "Ask the "+res.Owner+" team, or add a policy entry in review")
	}
	if minutes < 1 || minutes > res.MaxMin {
		return deny(fmt.Sprintf("%d minutes is over the %d minute limit", minutes, res.MaxMin), "Ask for less; request again if the work runs long")
	}
	if len(b.leases) >= maxLeases {
		return deny("Too many leases in this demo", "Press Reset demo")
	}
	l := &Lease{ID: fmt.Sprintf("L%d", len(b.leases)+1), Engineer: who, Resource: resource, Reason: reason, Minutes: minutes, State: "waiting for approval"}
	b.leases = append(b.leases, l)
	if res.Approval {
		b.record(who, "request held", l.ID+" "+resource+" needs a second person", true)
		return l, nil
	}
	return l, b.issueLocked(l, res)
}

func (b *Broker) issueLocked(l *Lease, res Resource) error {
	ttl := time.Duration(l.Minutes) * time.Minute
	now := b.now()
	if res.Kind == "database" {
		raw := make([]byte, 15)
		if _, err := rand.Read(raw); err != nil {
			return err
		}
		l.Secret = fmt.Sprintf("v-%s-%s / %s", l.Engineer, strings.ToLower(l.ID), strings.ToLower(base32.StdEncoding.EncodeToString(raw)))
	} else {
		id := fmt.Sprintf("spiffe://demo.internal/eng/%s/%s", l.Engineer, l.Resource)
		cert, err := b.ca.issue(id, now, ttl)
		if err != nil {
			return err
		}
		l.cert = cert
		l.Secret = fmt.Sprintf("x509 %s serial %x", id, cert.SerialNumber.Bytes()[:4])
	}
	l.State, l.Expires = "active", now.Add(ttl)
	b.record(l.Engineer, "credential issued", fmt.Sprintf("%s %s for %d min", l.ID, l.Resource, l.Minutes), true)
	return nil
}

func (b *Broker) lease(id string) *Lease {
	for _, l := range b.leases {
		if l.ID == id {
			return l
		}
	}
	return nil
}

func (b *Broker) Approve(id, approver string) error {
	b.mu.Lock()
	defer b.mu.Unlock()
	l := b.lease(id)
	eng, ok := findEngineer(approver)
	if l == nil || !ok {
		return errUnknown
	}
	res, _ := findResource(l.Resource)
	var d *Denial
	switch {
	case l.State != "waiting for approval":
		d = &Denial{l.ID + " is not waiting for approval", "Make a new request"}
	case approver == l.Engineer:
		d = &Denial{"Nobody approves their own request", "Choose a different approver"}
	case eng.Team != res.Owner:
		d = &Denial{approver + " does not own " + res.ID, "Choose someone on " + res.Owner}
	}
	if d != nil {
		b.record(approver, "approval refused", l.ID+": "+d.Rule, false)
		return d
	}
	l.Approver = approver
	b.record(approver, "approved", l.ID+" for "+l.Engineer, true)
	return b.issueLocked(l, res)
}

// Use is what the protected resource checks on every connection.
func (b *Broker) Use(id string) (string, error) {
	b.mu.Lock()
	defer b.mu.Unlock()
	l := b.lease(id)
	if l == nil {
		return "", errUnknown
	}
	var d *Denial
	switch {
	case l.State == "revoked":
		d = &Denial{l.ID + " was revoked", "Request access again"}
	case l.State != "active" && l.State != "expired":
		d = &Denial{l.ID + " has no credential yet", "Get it approved first"}
	case !b.now().Before(l.Expires) || (l.cert != nil && b.ca.verify(l.cert, b.now()) != nil):
		l.State = "expired"
		d = &Denial{l.ID + " expired; the copied credential is worthless", "Request access again"}
	}
	if d != nil {
		b.record(l.Engineer, "connection refused", d.Rule, false)
		return "", d
	}
	msg := l.Engineer + " connected to " + l.Resource
	b.record(l.Engineer, "connected", l.ID+" "+l.Resource, true)
	return msg, nil
}

func (b *Broker) Revoke(id string) error {
	b.mu.Lock()
	defer b.mu.Unlock()
	l := b.lease(id)
	if l == nil {
		return errUnknown
	}
	l.State = "revoked"
	b.record(l.Engineer, "revoked", l.ID+" "+l.Resource, true)
	return nil
}
