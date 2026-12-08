package llm

import (
	"context"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"
)

func TestValidate(t *testing.T) {
	facts := "4310 decrypts, 47.9x normal, 90 typical"
	if err := Validate("It is 47.9x the usual 90 rate.", facts); err != nil {
		t.Fatal(err)
	}
	if err := Validate("It is 48x normal.", facts); err == nil {
		t.Fatal("a number code did not compute must be rejected")
	}
}

func gw(t *testing.T, status int, body string) *Client {
	s := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(status)
		_, _ = w.Write([]byte(body))
	}))
	t.Cleanup(s.Close)
	return New(s.URL)
}

func TestAskPaths(t *testing.T) {
	ok := `{"choices":[{"message":{"content":"Rotate it within 90 minutes."}}],"x_tier":"fallback","x_label":"small model"}`
	a := gw(t, 200, ok).Ask(context.Background(), "s", "p", "90 minutes", "TEMPLATE", "v", 50)
	if a.Source != "model" || a.Tier != "fallback" || a.Label != "small model" {
		t.Fatalf("%+v", a)
	}
	bad := `{"choices":[{"message":{"content":"Within 7 minutes."}}],"x_tier":"free"}`
	if a := gw(t, 200, bad).Ask(context.Background(), "s", "p", "90", "TEMPLATE", "v", 50); a.Source != "template" || a.Text != "TEMPLATE" {
		t.Fatalf("invalid numbers must fall back: %+v", a)
	}
	if a := gw(t, 429, "{}").Ask(context.Background(), "s", "p", "", "TEMPLATE", "v", 50); a.Source != "template" {
		t.Fatalf("%+v", a)
	}
	var nilc *Client
	if a := nilc.Ask(context.Background(), "s", "p", "", "T", "v", 5); a.Tier != "offline" {
		t.Fatalf("%+v", a)
	}
}

func TestBusyRetriesThenAnswers(t *testing.T) {
	n := 0
	s := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		n++
		if n < 3 {
			w.WriteHeader(429)
			_, _ = w.Write([]byte(`{"error":{"limit":"busy","retry_after":1}}`))
			return
		}
		_, _ = w.Write([]byte(`{"choices":[{"message":{"content":"Done."}}],"x_tier":"fallback"}`))
	}))
	defer s.Close()
	c := New(s.URL)
	c.MaxWait = time.Millisecond
	if a := c.Ask(context.Background(), "s", "p", "", "T", "v", 5); a.Source != "model" || n != 3 {
		t.Fatalf("%+v after %d calls", a, n)
	}
	n = -10
	if a := c.Ask(context.Background(), "s", "p", "", "T", "v", 5); a.Source != "template" {
		t.Fatalf("persistent busy must fall back: %+v", a)
	}
}
