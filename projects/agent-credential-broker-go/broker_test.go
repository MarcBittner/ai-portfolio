package main

import (
	"encoding/json"
	"io"
	"net/http"
	"net/http/httptest"
	"net/url"
	"strings"
	"testing"
)

type client struct {
	t *testing.T
	h http.Handler
}

func (c client) do(method, path, token, idem string, form url.Values) (int, map[string]any, string) {
	r := httptest.NewRequest(method, path, strings.NewReader(form.Encode()))
	r.Header.Set("Content-Type", "application/x-www-form-urlencoded")
	if token != "" {
		r.Header.Set("Authorization", "Bearer "+token)
	}
	if idem != "" {
		r.Header.Set("Idempotency-Key", idem)
	}
	w := httptest.NewRecorder()
	c.h.ServeHTTP(w, r)
	b, _ := io.ReadAll(w.Body)
	var m map[string]any
	_ = json.Unmarshal(b, &m)
	return w.Code, m, string(b)
}

func (c client) token(scope, subject string) (int, string) {
	f := url.Values{"client_id": {"support-agent"}, "client_secret": {"demo-support-secret"}, "scope": {scope}, "grant_type": {"client_credentials"}}
	if subject != "" {
		_, m, _ := c.do("POST", "/idp/sign-in", "", "", url.Values{"person": {subject}})
		f.Set("grant_type", "urn:ietf:params:oauth:grant-type:token-exchange")
		f.Set("subject_token", m["id_token"].(string))
	}
	code, m, _ := c.do("POST", "/oauth/token", "", "", f)
	t, _ := m["access_token"].(string)
	return code, t
}

func (c client) want(code int, method, path, token, idem string) string {
	c.t.Helper()
	got, _, body := c.do(method, path, token, idem, nil)
	if got != code {
		c.t.Fatalf("%s %s: got %d want %d: %s", method, path, got, code, body)
	}
	return body
}

func setup(t *testing.T) (*Server, client) {
	s := NewServer("https://broker.test")
	return s, client{t, s.Handler()}
}

func TestScopeAndPolicy(t *testing.T) {
	s, c := setup(t)
	_, read := c.token("tickets:read", "")
	body := c.want(200, "GET", "/proxy/tickets", read, "")
	if strings.Contains(body, s.vault) {
		t.Fatal("vaulted credential leaked to the agent")
	}
	c.want(403, "POST", "/proxy/tickets", read, "")
	c.want(403, "GET", "/proxy/ticketsX", read, "")
	c.want(401, "GET", "/proxy/tickets", read+"x", "")
	if code, _ := c.token("deploy:write", ""); code != 400 {
		t.Fatalf("agent alone got deploy: %d", code)
	}
	if code, _ := c.token("deploy:write", "dana"); code != 400 {
		t.Fatalf("dana got deploy: %d", code)
	}
	_, sam := c.token("deploy:write", "sam")
	c.want(200, "POST", "/proxy/deploys", sam, "")
}

func TestExpiryRevocationRotation(t *testing.T) {
	_, c := setup(t)
	_, tok := c.token("tickets:read", "")
	c.want(200, "GET", "/proxy/tickets", tok, "")
	c.want(200, "POST", "/admin/rotate", "", "")
	c.want(200, "GET", "/proxy/tickets", tok, "")
	c.do("POST", "/admin/revoke", "", "", url.Values{"token": {tok}})
	c.want(401, "GET", "/proxy/tickets", tok, "")
	_, tok = c.token("tickets:read", "")
	c.want(200, "POST", "/admin/skip", "", "")
	c.want(401, "GET", "/proxy/tickets", tok, "")
}

func TestBreakerNodesIdempotency(t *testing.T) {
	s, c := setup(t)
	_, tok := c.token("tickets:read tickets:write", "")
	c.want(200, "POST", "/proxy/tickets", tok, "k1")
	c.want(200, "POST", "/proxy/tickets", tok, "k1")
	if s.upstream.writes != 1 {
		t.Fatalf("idempotent retry wrote %d times", s.upstream.writes)
	}
	c.want(200, "POST", "/admin/slow", "", "")
	for i := 0; i < tripAfter*3; i++ {
		c.want(503, "GET", "/proxy/tickets", tok, "")
	}
	c.want(503, "GET", "/proxy/tickets", tok, "")
	if a, budget := s.availability(); a >= sloTarget || budget >= 0 {
		t.Fatalf("outage did not spend the error budget: %v %v", a, budget)
	}
	c.want(200, "POST", "/admin/reset", "", "")
	_, tok = c.token("tickets:read", "")
	c.do("POST", "/admin/node", "", "", url.Values{"name": {"node-a"}})
	for i := 0; i < 4; i++ {
		c.want(200, "GET", "/proxy/tickets", tok, "")
	}
	if s.nodes[0].Served != 0 || s.nodes[1].Served != 2 {
		t.Fatalf("traffic not moved off the dead node: %d %d", s.nodes[0].Served, s.nodes[1].Served)
	}
}
