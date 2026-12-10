package llm

import (
	"context"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

const facts = "blamed change [E1]: sync (day3 13:46). rule burn 80.12. not blamed [E2]."

func TestValidate(t *testing.T) {
	if err := Validate("Change [E1] caused burn 80.12.", facts); err != nil {
		t.Fatal(err)
	}
	if Validate("Change [E9] caused it.", facts) == nil {
		t.Fatal("unknown citation must be rejected")
	}
	if Validate("Burn was 99.", facts) == nil {
		t.Fatal("invented number must be rejected")
	}
}

func serve(t *testing.T, content string) *Client {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Write([]byte(`{"choices":[{"message":{"content":"` + content + `"}}],"x_tier":"fallback","x_label":"small model"}`))
	}))
	t.Cleanup(srv.Close)
	return New(srv.URL)
}

func TestAskAcceptsAndRejects(t *testing.T) {
	a := serve(t, "Change [E1] fits.").Ask(context.Background(), "s", "p", facts, "tmpl", "v", 50)
	if a.Source != "model" || a.Tier != "fallback" {
		t.Fatalf("%+v", a)
	}
	b := serve(t, "Change [E7] fits.").Ask(context.Background(), "s", "p", facts, "tmpl", "v", 50)
	if b.Source != "template" || !strings.Contains(b.Label, "rejected") {
		t.Fatalf("%+v", b)
	}
	var c *Client
	if c.Ask(context.Background(), "s", "p", facts, "tmpl", "v", 50).Source != "template" {
		t.Fatal("nil client must give the template")
	}
}

func TestGatewayOfflineEchoIsNotAModelAnswer(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Write([]byte(`{"choices":[{"message":{"content":"[offline] Your input was: blamed change [E1]"}}],"x_tier":"offline","x_label":"offline text"}`))
	}))
	defer srv.Close()
	a := New(srv.URL).Ask(context.Background(), "s", "p", facts, "tmpl", "v", 50)
	if a.Source != "template" {
		t.Fatalf("%+v", a)
	}
}
