package api

import (
	"bytes"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

func do(t *testing.T, h http.Handler, method, path, body string) (int, map[string]any) {
	t.Helper()
	req := httptest.NewRequest(method, path, bytes.NewBufferString(body))
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, req)
	var out map[string]any
	_ = json.Unmarshal(rec.Body.Bytes(), &out)
	return rec.Code, out
}

func TestOrderIsQueuedThenExecutedInBlock(t *testing.T) {
	h := New().Handler()
	code, out := do(t, h, "POST", "/v1/orders", `{"trader":"alice","side":"sell","price":97,"qty":5}`)
	if code != 202 || out["queued"] != true {
		t.Fatalf("%d %v", code, out)
	}
	_, pool := do(t, h, "GET", "/v1/mempool", "")
	if len(pool["txs"].([]any)) != 1 {
		t.Fatalf("mempool %v", pool)
	}
	code, out = do(t, h, "POST", "/v1/blocks", "")
	if code != 200 || out["invariants_ok"] != true {
		t.Fatalf("%d %v", code, out)
	}
	if b := out["block"].(map[string]any); b["volume"].(float64) == 0 {
		t.Fatalf("a sell at 97 crosses the seeded bids and must trade: %v", b)
	}
}

func TestRejectsMalformedOrders(t *testing.T) {
	h := New().Handler()
	for _, body := range []string{`{}`, `{"trader":"a","side":"hold","price":1,"qty":1}`, `{"trader":"a","side":"buy","price":-1,"qty":1}`, `not json`} {
		if code, _ := do(t, h, "POST", "/v1/orders", body); code != 400 {
			t.Fatalf("%s -> %d", body, code)
		}
	}
}

func TestVerifyReproducesAndDetectsTamper(t *testing.T) {
	h := New().Handler()
	for i := 0; i < 5; i++ {
		do(t, h, "POST", "/v1/orders", `{"trader":"bob","side":"buy","price":101,"qty":3}`)
		do(t, h, "POST", "/v1/blocks", "")
	}
	_, ok := do(t, h, "POST", "/v1/verify", "")
	if ok["reproduced"] != true {
		t.Fatalf("%v", ok)
	}
	_, bad := do(t, h, "POST", "/v1/verify?tamper=1", "")
	if bad["reproduced"] != false || bad["first_mismatch"] != bad["tampered_height"] {
		t.Fatalf("%v", bad)
	}
}

func TestBench(t *testing.T) {
	_, out := do(t, New().Handler(), "POST", "/v1/bench?orders=2000", "")
	if out["replay_matches"] != true || out["invariants_ok"] != true || out["trades"].(float64) == 0 {
		t.Fatalf("%v", out)
	}
}

func TestWebSocketStreamsBlocks(t *testing.T) {
	s := New()
	srv := httptest.NewServer(s.Handler())
	defer srv.Close()
	conn, br := dial(t, srv.Listener.Addr().String())
	defer conn.Close()
	first := readFrame(t, conn, br)
	if !strings.Contains(first, `"type":"block"`) {
		t.Fatalf("first frame %s", first)
	}
	deadline := time.Now().Add(2 * time.Second)
	for s.hub.count() == 0 && time.Now().Before(deadline) {
		time.Sleep(10 * time.Millisecond)
	}
	http.Post(srv.URL+"/v1/blocks", "application/json", nil)
	next := readFrame(t, conn, br)
	if !strings.Contains(next, `"height":3`) {
		t.Fatalf("second frame %s", next)
	}
}
