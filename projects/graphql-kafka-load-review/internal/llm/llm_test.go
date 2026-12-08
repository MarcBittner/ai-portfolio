package llm

import (
	"context"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"
)

func TestBusyIsRetried(t *testing.T) {
	calls := 0
	g := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		calls++
		if calls < 3 {
			w.WriteHeader(429)
			_, _ = w.Write([]byte(`{"error":{"limit":"busy"}}`))
			return
		}
		_, _ = w.Write([]byte(`{"choices":[{"message":{"content":"{\"changes\":{\"dataloader\":true}}"}}],"x_tier":"fallback"}`))
	}))
	defer g.Close()
	c := New(g.URL, time.Second)
	c.RetryWait = time.Millisecond
	p, err := c.Propose(context.Background(), "s", "p", "v")
	if err != nil || calls != 3 || p.Tier != "fallback" {
		t.Fatal(p, err, calls)
	}
}
