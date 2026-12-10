package main

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"rpcrouter/internal/lab"
)

func TestEndpoints(t *testing.T) {
	h := handler(&server{reports: map[string]lab.Report{}})
	call := func(method, path, body string) (int, string) {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest(method, path, strings.NewReader(body)))
		return w.Code, w.Body.String()
	}
	for _, c := range []struct {
		method, path, body, want string
		code                     int
	}{
		{"GET", "/health", "", `"status":"ok"`, http.StatusOK},
		{"GET", "/", "", "RPC", http.StatusOK},
		{"POST", "/api/run", `{"fault":"stale_head","node":"eu-west-a"}`, `"verdict":"stale_head"`, http.StatusOK},
		{"POST", "/api/explain", `{"fault":"stale_head","node":"eu-west-a"}`, `"source":"template"`, http.StatusOK},
		{"POST", "/api/run", `{"fault":"x","node":"y"}`, "unknown fault", http.StatusBadRequest},
		{"POST", "/rpc?fault=down&node=us-east-a", `{"jsonrpc":"2.0","id":1,"method":"eth_blockNumber"}`, `"result":"0x`, http.StatusOK},
	} {
		code, body := call(c.method, c.path, c.body)
		if code != c.code || !strings.Contains(body, c.want) {
			t.Errorf("%s %s: %d %.200s", c.method, c.path, code, body)
		}
	}
}
