package llm

import (
	"context"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func TestValidate(t *testing.T) {
	facts := "E1: rebuffer 4.1 percent. E2: SSAI-04"
	ids := []string{"E1", "E2", "SSAI-04"}
	cases := map[string]bool{
		"Rebuffering is 4.1 percent [E1].":     true,
		"Rebuffering is 9.9 percent [E1].":     false,
		"Rebuffering is 4.1 percent [E7].":     false,
		"Rebuffering is 4.1 percent.":          false,
		"The creative is the cause [SSAI-04].": true,
	}
	for reply, ok := range cases {
		if err := Validate(reply, facts, ids); (err == nil) != ok {
			t.Errorf("%q: err=%v want ok=%v", reply, err, ok)
		}
	}
}

func gw(t *testing.T, content string, status int) *Client {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(status)
		w.Write([]byte(`{"choices":[{"message":{"content":` + quote(content) + `}}],"x_tier":"fallback","x_label":"small model"}`))
	}))
	t.Cleanup(srv.Close)
	return New(srv.URL)
}

func quote(s string) string { return `"` + strings.ReplaceAll(s, `"`, `\"`) + `"` }

func TestAskLabelsAndRejects(t *testing.T) {
	a := gw(t, "Rebuffering is 4.1 percent [E1].", 200).Ask(context.Background(), "s", "p", "E1 4.1", []string{"E1"}, "template", "v", 50)
	if a.Source != "model" || a.Tier != "fallback" {
		t.Fatalf("%+v", a)
	}
	b := gw(t, "Rebuffering is 7 percent [E1].", 200).Ask(context.Background(), "s", "p", "E1 4.1", []string{"E1"}, "template", "v", 50)
	if b.Source != "template" || !strings.Contains(b.Label, "rejected") || b.Text != "template" {
		t.Fatalf("%+v", b)
	}
	var nilc *Client
	if c := nilc.Ask(context.Background(), "s", "p", "", nil, "template", "v", 5); c.Source != "template" {
		t.Fatalf("%+v", c)
	}
}
