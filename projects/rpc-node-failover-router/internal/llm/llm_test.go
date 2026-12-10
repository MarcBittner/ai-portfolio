package llm

import (
	"context"
	"net/http"
	"net/http/httptest"
	"testing"
)

func TestValidate(t *testing.T) {
	facts := "[E1] node eu-west-a: max block lag 40"
	if err := Validate("eu-west-a is 40 blocks behind [E1].", facts); err != nil {
		t.Fatal(err)
	}
	for _, bad := range []string{"It is 900 blocks behind.", "See [E7].", "Traffic moved to eu-north-a.", "Scale E1 next."} {
		if Validate(bad, facts) == nil {
			t.Errorf("accepted %q", bad)
		}
	}
}

func TestAskLabelsRejectedReply(t *testing.T) {
	s := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		_, _ = w.Write([]byte(`{"choices":[{"message":{"content":"Lag is 7777."}}],"x_tier":"fallback"}`))
	}))
	defer s.Close()
	a := New(s.URL).Ask(context.Background(), "s", "p", "lag 40", "template text", "t", 50)
	if a.Source != "template" || a.Text != "template text" {
		t.Fatalf("got %+v", a)
	}
}
