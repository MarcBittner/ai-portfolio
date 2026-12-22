package main

import (
	"encoding/json"
	"errors"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

func testBroker() *Broker {
	at := time.Date(2026, 1, 5, 9, 0, 0, 0, time.UTC)
	return NewBroker(func() time.Time { return at })
}

func denied(t *testing.T, err error, want string) {
	t.Helper()
	var d *Denial
	if !errors.As(err, &d) || !strings.Contains(d.Error(), want) {
		t.Fatalf("want refusal containing %q, got %v", want, err)
	}
}

func TestReadAccessIsIssuedAtOnceAndExpires(t *testing.T) {
	b := testBroker()
	l, err := b.Request("maya", "orders-db-read", "INC-1", 15)
	if err != nil || l.State != "active" || l.Secret == "" {
		t.Fatal(l, err)
	}
	if _, err := b.Use(l.ID); err != nil {
		t.Fatal(err)
	}
	b.Skip(16 * time.Minute)
	_, err = b.Use(l.ID)
	denied(t, err, "expired")
}

func TestPolicyRefusals(t *testing.T) {
	b := testBroker()
	_, err := b.Request("priya", "orders-db-read", "curious", 10)
	denied(t, err, "belongs to checkout")
	_, err = b.Request("maya", "orders-db-read", "INC-1", 600)
	denied(t, err, "over the 60 minute limit")
	_, err = b.Request("maya", "orders-db-read", "  ", 10)
	denied(t, err, "reason is required")
}

func TestWriteAccessNeedsAnotherOwner(t *testing.T) {
	b := testBroker()
	l, err := b.Request("maya", "orders-db-write", "INC-2", 30)
	if err != nil || l.Secret != "" {
		t.Fatal(l, err)
	}
	_, err = b.Use(l.ID)
	denied(t, err, "no credential yet")
	denied(t, b.Approve(l.ID, "maya"), "own request")
	denied(t, b.Approve(l.ID, "priya"), "does not own")
	if err := b.Approve(l.ID, "theo"); err != nil || l.Secret == "" {
		t.Fatal(err)
	}
	denied(t, b.Approve(l.ID, "theo"), "not waiting")
	b.Revoke(l.ID)
	_, err = b.Use(l.ID)
	denied(t, err, "revoked")
}

func TestCertificateIdentityAndExpiry(t *testing.T) {
	b := testBroker()
	l, err := b.Request("priya", "dispatch-cluster", "deploy check", 45)
	if err != nil {
		t.Fatal(err)
	}
	if got := l.cert.URIs[0].String(); got != "spiffe://demo.internal/eng/priya/dispatch-cluster" {
		t.Fatal(got)
	}
	if err := b.ca.verify(l.cert, b.now()); err != nil {
		t.Fatal(err)
	}
	if b.ca.verify(l.cert, b.now().Add(time.Hour)) == nil {
		t.Fatal("expired certificate verified")
	}
	if newAuthority(b.now()).verify(l.cert, b.now()) == nil {
		t.Fatal("certificate verified against another CA")
	}
}

func TestMigrationRefusesToCauseAnOutage(t *testing.T) {
	b := testBroker()
	denied(t, b.Step("order-api", "move"), "no new path")
	if err := b.Step("order-api", "add"); err != nil {
		t.Fatal(err)
	}
	denied(t, b.Step("order-api", "revoke"), "nightly-refunds cron")
	for i := 0; i < 2; i++ {
		if err := b.Step("order-api", "move"); err != nil {
			t.Fatal(err)
		}
	}
	if err := b.Step("order-api", "revoke"); err != nil {
		t.Fatal(err)
	}
}

func TestClassIsEliminatedOnlyWhenNoServiceCarriesIt(t *testing.T) {
	b := testBroker()
	finish := func(name string) {
		b.Step(name, "add")
		for b.Step(name, "move") == nil {
		}
		if err := b.Step(name, "revoke"); err != nil {
			t.Fatal(err)
		}
	}
	gone := func() map[string]bool {
		m := map[string]bool{}
		for _, c := range classes(b.services) {
			m[c.Name] = c.Eliminated
		}
		return m
	}
	finish("order-api")
	if !gone()["leaked static password"] || gone()["shared account"] {
		t.Fatal(gone())
	}
	finish("courier-router")
	if !gone()["shared account"] {
		t.Fatal(gone())
	}
}

func TestLogDetectsAnEdit(t *testing.T) {
	b := testBroker()
	b.Request("maya", "orders-db-read", "INC-1", 15)
	b.Request("priya", "orders-db-read", "x", 15)
	if n := verifyLog(b.log); n != 0 {
		t.Fatal(n)
	}
	b.log[0].Actor = "someone else"
	if n := verifyLog(b.log); n != 1 {
		t.Fatal(n)
	}
}

func TestHTTP(t *testing.T) {
	h := handler(testBroker())
	call := func(method, path, body string) *httptest.ResponseRecorder {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest(method, path, strings.NewReader(body)))
		return w
	}
	if w := call("POST", "/api/request", `{"engineer":"maya","resource":"orders-db-read","reason":"INC","minutes":15}`); w.Code != http.StatusOK {
		t.Fatal(w.Code, w.Body)
	}
	if w := call("POST", "/api/request", `{"engineer":"priya","resource":"orders-db-read","reason":"INC","minutes":15}`); w.Code != http.StatusForbidden {
		t.Fatal(w.Code, w.Body)
	}
	if w := call("POST", "/api/use", `{"lease":"L99"}`); w.Code != http.StatusNotFound {
		t.Fatal(w.Code)
	}
	var s state
	if err := json.Unmarshal(call("GET", "/api/state", "").Body.Bytes(), &s); err != nil || len(s.Leases) != 1 || len(s.Services) != 3 {
		t.Fatal(err, len(s.Leases))
	}
	for _, path := range []string{"/", "/health"} {
		if w := call("GET", path, ""); w.Code != http.StatusOK {
			t.Fatal(path, w.Code)
		}
	}
}
