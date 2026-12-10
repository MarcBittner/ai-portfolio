package mapper

import (
	"context"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"

	"recordingest/internal/ingest"
)

func group(code string) ingest.Group {
	p := ingest.New()
	for _, r := range ingest.Sample() {
		p.Receive(r)
	}
	for _, g := range p.Groups() {
		if g.Code == code {
			return g
		}
	}
	panic(code)
}

func TestEval(t *testing.T) {
	r := Eval()
	for _, c := range r.Cases {
		if c.Got != c.Want {
			t.Errorf("%s (%s): got %v", c.Name, c.Kind, c.Got)
		}
	}
}

func TestTableKnowsSynonymsAndAdmitsGaps(t *testing.T) {
	p, err := Table(group("GLU-SER"))
	if err != nil || !Verify(p.Rule, group("GLU-SER")).OK {
		t.Fatal(p, err)
	}
	if _, err := Table(group("SUGAR-3MO")); err == nil {
		t.Fatal("table should not guess an unknown code")
	}
}

func TestModelReplyCannotChooseTenant(t *testing.T) {
	s := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		w.Write([]byte(`{"choices":[{"message":{"content":"{\"loinc\":\"2345-7\",\"factor\":18.016,\"tenant\":\"someone-else\"}"}}],"x_tier":"free","x_label":"stub"}`))
	}))
	defer s.Close()
	p, err := NewModel(s.URL, time.Second).Propose(context.Background(), group("GLU-SER"), "t")
	if err != nil || p.Rule.Tenant != "cedar-clinics" || p.By != "model: stub" {
		t.Fatal(p, err)
	}
}

func TestOfflineGatewayIsAnError(t *testing.T) {
	s := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		w.Write([]byte(`{"choices":[{"message":{"content":"x"}}],"x_tier":"offline"}`))
	}))
	defer s.Close()
	if _, err := NewModel(s.URL, time.Second).Propose(context.Background(), group("HGB"), "t"); err == nil {
		t.Fatal("expected error")
	}
}
