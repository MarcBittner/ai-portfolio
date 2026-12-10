package llm

import (
	"context"
	"net/http"
	"net/http/httptest"
	"testing"
)

const facts = "Minute 21: 2400 queries per second, 3 serving nodes, p95 2000 ms, target 150 ms. Action: add 6 nodes."

func TestValidate(t *testing.T) {
	if err := Validate("At 2400 queries per second p95 hit 2000 ms against 150 ms, so it added 6 nodes.", facts); err != nil {
		t.Error(err)
	}
	if Validate("It added 7 nodes.", facts) == nil {
		t.Error("accepted an invented number")
	}
}

func TestAskFallsBack(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		w.Write([]byte(`{"choices":[{"message":{"content":"It added 9.99 nodes."}}],"x_tier":"fallback"}`))
	}))
	defer srv.Close()
	if a := New(srv.URL).Ask(context.Background(), "s", "p", facts, "template text", "v", 50); a.Source != "template" || a.Text != "template text" {
		t.Errorf("got %+v", a)
	}
	var none *Client
	if a := none.Ask(context.Background(), "s", "p", facts, "template text", "v", 50); a.Source != "template" {
		t.Errorf("got %+v", a)
	}
}

func TestAskUsesModel(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		w.Write([]byte(`{"choices":[{"message":{"content":"p95 reached 2000 ms, so it added 6 nodes."}}],"x_tier":"fallback","x_label":"small CPU model"}`))
	}))
	defer srv.Close()
	if a := New(srv.URL).Ask(context.Background(), "s", "p", facts, "template", "v", 50); a.Source != "model" || a.Label != "small CPU model" {
		t.Errorf("got %+v", a)
	}
}
