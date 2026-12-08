package llm

import (
	"context"
	"errors"
	"net/http"
	"net/http/httptest"
	"testing"
)

func TestChatParsesTierAndLabel(t *testing.T) {
	s := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Write([]byte(`{"choices":[{"message":{"content":" hi "}}],"x_tier":"fallback","x_label":"Qwen on CPU"}`))
	}))
	defer s.Close()
	got, err := New(s.URL).Chat(context.Background(), "s", "u", "v", 10)
	if err != nil || got.Text != "hi" || got.Tier != "fallback" || got.Label != "Qwen on CPU" {
		t.Fatalf("%+v %v", got, err)
	}
}

func TestChat429IsBusy(t *testing.T) {
	s := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { w.WriteHeader(429) }))
	defer s.Close()
	if _, err := New(s.URL).Chat(context.Background(), "s", "u", "v", 10); !errors.Is(err, ErrBusy) {
		t.Fatal(err)
	}
}

func TestNewEmptyIsNil(t *testing.T) {
	if New("") != nil {
		t.Fatal("want nil")
	}
}
