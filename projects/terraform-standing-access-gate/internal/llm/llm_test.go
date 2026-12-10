package llm

import (
	"context"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"
)

func TestRetriesWhenTheQueueIsFull(t *testing.T) {
	retryWait = time.Millisecond
	calls := 0
	s := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		if calls++; calls == 1 {
			w.Header().Set("Retry-After", "10")
			w.WriteHeader(http.StatusTooManyRequests)
			return
		}
		_, _ = w.Write([]byte(`{"model":"m","x_tier":"fallback","choices":[{"message":{"content":"ok"}}]}`))
	}))
	defer s.Close()
	t.Setenv("LLM_GATEWAY_URL", s.URL)
	r, err := Gateway()(context.Background(), "v", "s", "u", 10)
	if err != nil || r.Text != "ok" || calls != 2 {
		t.Fatal(r, err, calls)
	}
}
