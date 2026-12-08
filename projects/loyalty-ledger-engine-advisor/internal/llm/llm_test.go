package llm

import (
	"context"
	"errors"
	"net/http"
	"net/http/httptest"
	"testing"
)

func TestChat(t *testing.T) {
	var visitor string
	ts := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		visitor = r.Header.Get("x-visitor-id")
		w.Write([]byte(`{"choices":[{"message":{"content":" hi "}}],"x_tier":"fallback","x_label":"small"}`))
	}))
	defer ts.Close()
	r, err := New(ts.URL).Chat(context.Background(), "s", "u", "1.2.3.4", 10)
	if err != nil || r.Text != "hi" || r.Tier != "fallback" || r.Label != "small" || visitor != "1.2.3.4" {
		t.Fatalf("%+v %v %q", r, err, visitor)
	}
}

func TestBusyAndErrors(t *testing.T) {
	code := 429
	ts := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { w.WriteHeader(code) }))
	defer ts.Close()
	if _, err := New(ts.URL).Chat(context.Background(), "s", "u", "v", 10); !errors.Is(err, ErrBusy) {
		t.Fatal(err)
	}
	code = 500
	if _, err := New(ts.URL).Chat(context.Background(), "s", "u", "v", 10); err == nil || errors.Is(err, ErrBusy) {
		t.Fatal(err)
	}
	if New("") != nil {
		t.Fatal("empty URL means no client")
	}
}
