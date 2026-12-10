package llm

import (
	"context"
	"net/http"
	"net/http/httptest"
	"testing"
)

const facts = "[E1] probe round 6, drain, 108.0 ms against 68.0 ms"

func reply(body string) *Client {
	s := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) { _, _ = w.Write([]byte(body)) }))
	return New(s.URL)
}

func TestInventedNumberIsRejected(t *testing.T) {
	a := reply(`{"choices":[{"message":{"content":"Latency hit 500 ms [E1]."}}],"x_tier":"fallback"}`).Ask(context.Background(), "s", "p", facts, "template", "v", 50)
	if a.Source != "template" {
		t.Fatalf("got %+v", a)
	}
}

func TestInventedCitationIsRejected(t *testing.T) {
	if Validate("Drained [E9].", facts) == nil {
		t.Fatal("accepted")
	}
}

func TestGroundedReplyIsShown(t *testing.T) {
	a := reply(`{"choices":[{"message":{"content":"Drained at round 6, 108.0 ms [E1]."}}],"x_tier":"fallback"}`).Ask(context.Background(), "s", "p", facts, "template", "v", 50)
	if a.Source != "model" {
		t.Fatalf("got %+v", a)
	}
}

func TestUncitedReplyIsRejected(t *testing.T) {
	if Validate("Drained at round 6.", facts) == nil {
		t.Fatal("accepted")
	}
}
