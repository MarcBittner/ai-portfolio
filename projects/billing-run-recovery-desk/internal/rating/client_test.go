package rating

import (
	"context"
	"encoding/json"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"reflect"
	"testing"

	"billingrecovery/internal/recovery"
)

type contract struct {
	Request  json.RawMessage `json:"request"`
	Response json.RawMessage `json:"response"`
}

func readContract(t *testing.T) contract {
	t.Helper()
	raw, err := os.ReadFile("../../contract/rating_v1.json")
	if err != nil {
		t.Fatal(err)
	}
	var c contract
	if err := json.Unmarshal(raw, &c); err != nil {
		t.Fatal(err)
	}
	return c
}

var asked = []recovery.Invoice{
	{ID: "INV-1", Currency: "USD", Plan: "growth", Orders: 1730, ServiceDays: 31, PeriodDays: 31, Credit: 2000, TaxBps: 825},
	{ID: "INV-2", Currency: "USD", Plan: "gold", ServiceDays: 31, PeriodDays: 31},
	{ID: "INV-3", Currency: "USD"},
}

// The Ruby tests check the same file from the other side.
func TestContract(t *testing.T) {
	c := readContract(t)
	calls := 0
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		calls++
		body, _ := io.ReadAll(r.Body)
		var got, want any
		if json.Unmarshal(body, &got) != nil || json.Unmarshal(c.Request, &want) != nil || !reflect.DeepEqual(got, want) {
			t.Errorf("request differs from the contract: %s", body)
		}
		w.Write(c.Response)
	}))
	defer srv.Close()
	client := &Client{URL: srv.URL, HTTP: srv.Client()}
	for range 2 {
		rated, err := client.Rate(context.Background(), asked)
		if err != nil {
			t.Fatal(err)
		}
		if len(rated) != 2 || rated["INV-1"].Due != 10176 || len(rated["INV-1"].Lines) != 4 || rated["INV-2"].Error == "" {
			t.Fatalf("%+v", rated)
		}
	}
	if calls != 1 {
		t.Errorf("the same question was asked %d times", calls)
	}
}

func TestAnAnswerThatIsNotCompleteIsAnError(t *testing.T) {
	for name, body := range map[string]string{
		"other version": `{"version":"v2","results":[]}`,
		"row missing":   `{"version":"v1","results":[{"invoice_id":"INV-1","due_minor":1}]}`,
		"wrong row":     `{"version":"v1","results":[{"invoice_id":"INV-1","due_minor":1},{"invoice_id":"X","due_minor":1}]}`,
		"not json":      `<html>`,
	} {
		srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) { io.WriteString(w, body) }))
		if rated, err := (&Client{URL: srv.URL, HTTP: srv.Client()}).Rate(context.Background(), asked); err == nil {
			t.Errorf("%s: accepted %+v", name, rated)
		}
		srv.Close()
	}
}
