package metrics

import (
	"context"
	"net/http"
	"net/http/httptest"
	"os"
	"strings"
	"testing"
	"time"
)

func TestCSV(t *testing.T) {
	s, err := ReadCSV(strings.NewReader("timestamp,node,metric,value\n2026-12-22T00:01:00Z,n1,Evictions,4\n2026-12-22T00:00:00Z,n1,Evictions,2\n2026-12-22T00:00:00Z,n1,Unknown,9\n"))
	if err != nil {
		t.Fatal(err)
	}
	mean, max, n := s.Recent("n1", Evictions, time.Hour)
	if n != 2 || mean != 3 || max != 4 || s.Has("Unknown") {
		t.Fatalf("mean %v max %v n %d", mean, max, n)
	}
	for _, bad := range []string{"a,b\n1,2\n", "timestamp,node,metric,value\nyesterday,n,Evictions,1\n", "timestamp,node,metric,value\n"} {
		if _, err := ReadCSV(strings.NewReader(bad)); err == nil {
			t.Errorf("accepted %q", bad)
		}
	}
}

func TestExampleCSVParses(t *testing.T) {
	f, err := os.Open("../../web/example-metrics-generated.csv")
	if err != nil {
		t.Fatal(err)
	}
	defer f.Close()
	if s, err := ReadCSV(f); err != nil || !s.Has(EngineCPU) || len(s.Nodes()) != 3 {
		t.Fatal(err)
	}
}

func TestPrometheus(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Write([]byte(`{"status":"success","data":{"result":[{"metric":{"instance":"redis://10.0.0.1:6379"},"values":[[1000,"1.5"],[1005,"NaN"]]}]}}`))
	}))
	defer srv.Close()
	s, err := Prometheus(context.Background(), srv.URL, time.Minute)
	if err != nil {
		t.Fatal(err)
	}
	if _, _, n := s.Recent("10.0.0.1:6379", EngineCPU, time.Hour); n != 1 {
		t.Fatalf("%v", s.Data)
	}
}
