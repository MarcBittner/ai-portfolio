package llm

import (
	"context"
	"net/http"
	"net/http/httptest"
	"testing"
)

const facts = "Cluster asked about: gke-usw1\nBlocked by kubernetes version: needs 1.30 or newer; cluster runs 1.29"

func TestValidate(t *testing.T) {
	if err := Validate("gke-usw1 runs 1.29 but the service needs 1.30.", facts); err != nil {
		t.Error(err)
	}
	for _, bad := range []string{"It runs 1.28.", "Use eks-usw2 instead."} {
		if Validate(bad, facts) == nil {
			t.Errorf("accepted %q", bad)
		}
	}
}

func TestAskFallsBack(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		w.Write([]byte(`{"choices":[{"message":{"content":"It runs 9.99."}}],"x_tier":"fallback"}`))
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
