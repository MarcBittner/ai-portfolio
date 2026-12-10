package assist

import (
	"context"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"

	"multi-provider-gpu-fleet-console/internal/fleet"
)

var sets = []string{"speech-corpus", "web-text", "clinic-audio"}

const ask = "I need 16 H100s for 8 hours to finetune on the speech corpus tonight"

func TestRules(t *testing.T) {
	s, err := Rules(ask, sets)
	if err != nil || s != (fleet.Spec{GPU: "H100", Count: 16, Hours: 8, Dataset: "speech-corpus"}) {
		t.Fatalf("%+v %v", s, err)
	}
	if _, err := Rules("some GPUs please", sets); err == nil {
		t.Fatal("vague request accepted")
	}
}

func TestCheckRejectsInventedValues(t *testing.T) {
	good := `{"gpu":"H100","count":16,"hours":8,"dataset":"speech-corpus"}`
	if _, err := Check("Sure: "+good, ask, sets); err != nil {
		t.Fatal(err)
	}
	for _, bad := range []string{
		`{"gpu":"H100","count":64,"hours":8,"dataset":"speech-corpus"}`,
		`{"gpu":"A100","count":16,"hours":8,"dataset":"speech-corpus"}`,
		`{"gpu":"H100","count":16,"hours":100,"dataset":"speech-corpus"}`,
		`{"gpu":"H100","count":16,"hours":8,"dataset":"web-text"}`,
		`sixteen please`,
	} {
		if _, err := Check(bad, ask, sets); err == nil {
			t.Errorf("accepted %s", bad)
		}
	}
}

func TestReadLabelsWhoAnswered(t *testing.T) {
	reply := `{"choices":[{"message":{"content":"{\"gpu\":\"H100\",\"count\":16,\"hours\":8,\"dataset\":\"speech-corpus\"}"}}],"x_tier":"free","x_label":"test model"}`
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) { _, _ = w.Write([]byte(reply)) }))
	defer srv.Close()
	_, src, err := Model{URL: srv.URL, Timeout: time.Second}.Read(context.Background(), "v", ask, sets)
	if err != nil || src.By != "model" || src.Label != "test model" {
		t.Fatalf("%+v %v", src, err)
	}
	_, src, err = Model{}.Read(context.Background(), "v", ask, sets)
	if err != nil || src.By != "rules" {
		t.Fatalf("%+v %v", src, err)
	}
}

func TestGrounded(t *testing.T) {
	if Grounded("fixed in 5 minutes", "started 52 minutes ago") {
		t.Fatal("invented number accepted")
	}
}
