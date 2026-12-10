package toll

import (
	"context"
	"net/http"
	"net/http/httptest"
	"sync"
	"testing"
	"time"
)

func TestEvalPasses(t *testing.T) {
	if r := Eval(); !r.Pass {
		t.Fatalf("%+v", r)
	}
}

func TestConcurrentRetriesBillOnce(t *testing.T) {
	reg, l := Registry(), NewLedger(10)
	var wg sync.WaitGroup
	charged := make(chan int64, 200)
	for i := 0; i < 200; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			charged <- Handle(reg, l, Request{"same", "/news/x", "ExampleTrainBot/1.0", "192.0.2.1"}).Charged
		}()
	}
	wg.Wait()
	close(charged)
	var sum int64
	for c := range charged {
		sum += c
	}
	if s := l.Statement(10); sum != 12000 || s.Micros != 12000 || s.Retries != 199 || len(s.Records) != 1 {
		t.Fatalf("sum=%d %+v", sum, s)
	}
}

func TestBurstIsExact(t *testing.T) {
	b := RunBurst(2000, 32, 7)
	if !b.Exact || b.NaiveBilled <= b.Billed {
		t.Fatalf("%+v", b)
	}
}

func TestFullLedgerRefuses(t *testing.T) {
	reg, l := Registry(), NewLedger(1)
	Handle(reg, l, Request{"1", "/news/x", "ExampleTrainBot/1.0", "192.0.2.1"})
	if d := Handle(reg, l, Request{"2", "/news/x", "ExampleTrainBot/1.0", "192.0.2.1"}); d.Status != 503 || d.Charged != 0 {
		t.Fatalf("%+v", d)
	}
}

func model(t *testing.T, reply string) *Model {
	s := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) { w.Write([]byte(reply)) }))
	t.Cleanup(s.Close)
	return NewModel(s.URL, time.Second)
}

const ua = "NimbusFetcher/0.3 (fetches pages to answer user questions)"

func TestModelAnswerUsedWhenEvidenceIsReal(t *testing.T) {
	m := model(t, `{"choices":[{"message":{"content":"{\"purpose\":\"answer\",\"evidence\":\"answer user questions\"}"}}],"x_label":"m"}`)
	if p := Classify(context.Background(), m, ua, "v"); p.DecidedBy != "model" || p.Purpose != "answer" || p.Token != "NimbusFetcher" {
		t.Fatalf("%+v", p)
	}
}

func TestInventedEvidenceFallsBackToRules(t *testing.T) {
	m := model(t, `{"choices":[{"message":{"content":"{\"purpose\":\"training\",\"evidence\":\"collects training data\"}"}}]}`)
	if p := Classify(context.Background(), m, ua, "v"); p.DecidedBy != "rules" || p.Purpose != "answer" {
		t.Fatalf("%+v", p)
	}
}

func TestNoGatewayAndGenericAgents(t *testing.T) {
	if p := Classify(context.Background(), nil, "UptimePing/1.0 (status monitor)", "v"); p.Purpose != NotAI {
		t.Fatalf("%+v", p)
	}
	if Token("python-requests/2.31") != "" || Token("Mozilla/5.0") != "" {
		t.Fatal("generic agents must not become registry entries")
	}
}
