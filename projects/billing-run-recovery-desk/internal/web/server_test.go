package web

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"net/http"
	"net/http/httptest"
	"os"
	"strings"
	"sync"
	"testing"

	"billingrecovery/internal/recovery"
)

func rated(context.Context, []recovery.Invoice) (map[string]recovery.Rated, error) {
	raw, err := os.ReadFile("../../sample/testdata/rated.json")
	if err != nil {
		return nil, err
	}
	var out map[string]recovery.Rated
	return out, json.Unmarshal(raw, &out)
}

func post(h http.Handler, body any) (int, map[string]any) {
	raw, _ := json.Marshal(body)
	w := httptest.NewRecorder()
	h.ServeHTTP(w, httptest.NewRequest("POST", "/api/v1/desk", bytes.NewReader(raw)))
	var out map[string]any
	json.Unmarshal(w.Body.Bytes(), &out)
	return w.Code, out
}

func TestAStalePlanIsAConflictAndNamesTheStep(t *testing.T) {
	code, out := post(Handler(rated), map[string]any{"ops": []recovery.Op{{Type: "sample"}, {Type: "approve", Plan: "00000000"}}})
	if code != http.StatusConflict || out["index"] != float64(1) || !strings.Contains(out["error"].(string), "out of date") {
		t.Fatal(code, out)
	}
}

func TestAnotherSystemDownIs424AndNever502(t *testing.T) {
	h := Handler(func(context.Context, []recovery.Invoice) (map[string]recovery.Rated, error) {
		return nil, errors.New("refused")
	})
	code, out := post(h, map[string]any{})
	if code != http.StatusOK || out["rating_down"] != true {
		t.Fatal(code, out["rating_down"])
	}
	code, _ = post(h, map[string]any{"ops": []recovery.Op{{Type: "approve", Plan: out["plan"].(string)}}})
	if code != http.StatusFailedDependency {
		t.Fatal(code)
	}
}

func TestBrokenRequests(t *testing.T) {
	h := Handler(rated)
	for body, want := range map[string]int{"{": 422, `{"ops":7}`: 422, `{"ops":[{"type":"files"}]}`: 422,
		`{"ops":[{"type":"sample"},{"type":"dance"}]}`: 409, `{"ops":[{"type":"settings"}]}`: 409,
		`{"ops":"` + strings.Repeat("x", maxBody) + `"}`: 413} {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest("POST", "/api/v1/desk", strings.NewReader(body)))
		if w.Code != want {
			t.Errorf("%.40s: got %d, want %d", body, w.Code, want)
		}
	}
}

func TestReadersDoNotMeet(t *testing.T) {
	h := Handler(rated)
	_, start := post(h, map[string]any{})
	mine := []recovery.Op{{Type: "sample"}, {Type: "approve", Plan: start["plan"].(string)}, {Type: "run"}}
	var wg sync.WaitGroup
	for i := range 20 {
		wg.Add(1)
		go func() {
			defer wg.Done()
			ops, want := mine, "waiting"
			if i%2 == 0 {
				ops, want = mine[:1], "plan"
			}
			if _, out := post(h, map[string]any{"ops": ops}); out["phase"] != want {
				t.Errorf("got %v, want %s", out["phase"], want)
			}
		}()
	}
	wg.Wait()
}
