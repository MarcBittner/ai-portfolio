package lab

import (
	"context"
	crand "crypto/rand"
	"errors"
	"math/rand/v2"
	"sort"
	"sync"
	"time"

	"github.com/prometheus/client_golang/prometheus"
	"go.opentelemetry.io/otel/attribute"
	sdktrace "go.opentelemetry.io/otel/sdk/trace"
	"go.opentelemetry.io/otel/trace"
)

type Span struct {
	Name    string            `json:"name"`
	ID      string            `json:"span_id"`
	Parent  string            `json:"parent_id,omitempty"`
	StartUS int64             `json:"start_us"`
	Micros  int64             `json:"duration_us"`
	Attrs   map[string]string `json:"attributes,omitempty"`
}

type Trace struct {
	ID    string    `json:"trace_id"`
	At    time.Time `json:"at"`
	Spans []Span    `json:"spans"`
}

// Traces keeps the last few finished traces in memory, as an exporter would
// send them to a collector.
type Traces struct {
	mu    sync.Mutex
	open  map[trace.TraceID][]sdktrace.ReadOnlySpan
	byID  map[string]Trace
	order []string
}

func NewTraces() *Traces {
	return &Traces{open: map[trace.TraceID][]sdktrace.ReadOnlySpan{}, byID: map[string]Trace{}}
}

func (t *Traces) ExportSpans(_ context.Context, spans []sdktrace.ReadOnlySpan) error {
	t.mu.Lock()
	defer t.mu.Unlock()
	for _, s := range spans {
		id := s.SpanContext().TraceID()
		if len(t.open) > 500 {
			clear(t.open)
		}
		t.open[id] = append(t.open[id], s)
		if s.Parent().IsValid() && !s.Parent().IsRemote() {
			continue
		}
		t.finish(id)
	}
	return nil
}

func (t *Traces) finish(id trace.TraceID) {
	spans := t.open[id]
	delete(t.open, id)
	sort.Slice(spans, func(i, j int) bool { return spans[i].StartTime().Before(spans[j].StartTime()) })
	out := Trace{ID: id.String(), At: spans[0].StartTime()}
	for _, s := range spans {
		sp := Span{Name: s.Name(), ID: s.SpanContext().SpanID().String(), StartUS: s.StartTime().Sub(out.At).Microseconds(),
			Micros: s.EndTime().Sub(s.StartTime()).Microseconds(), Attrs: map[string]string{}}
		if s.Parent().IsValid() && !s.Parent().IsRemote() {
			sp.Parent = s.Parent().SpanID().String()
		}
		for _, a := range s.Attributes() {
			sp.Attrs[string(a.Key)] = a.Value.Emit()
		}
		out.Spans = append(out.Spans, sp)
	}
	t.byID[out.ID] = out
	t.order = append(t.order, out.ID)
	if len(t.order) > 50 {
		delete(t.byID, t.order[0])
		t.order = t.order[1:]
	}
}

func (t *Traces) Shutdown(context.Context) error { return nil }

// Get returns the trace with the id, or the latest when id is empty.
func (t *Traces) Get(id string) (Trace, bool) {
	t.mu.Lock()
	defer t.mu.Unlock()
	if id == "" && len(t.order) > 0 {
		id = t.order[len(t.order)-1]
	}
	tr, ok := t.byID[id]
	return tr, ok
}

type apiMetrics struct {
	requests *prometheus.CounterVec
	duration prometheus.Histogram
	answers  *prometheus.CounterVec
}

func newMetrics(reg prometheus.Registerer, store *Store) *apiMetrics {
	m := &apiMetrics{
		requests: prometheus.NewCounterVec(prometheus.CounterOpts{Name: "lookup_requests_total", Help: "Device lookups by status code."}, []string{"code"}),
		duration: prometheus.NewHistogram(prometheus.HistogramOpts{Name: "lookup_duration_seconds", Help: "Time inside the API.",
			Buckets: []float64{.001, .0025, .005, .01, .025, .05, .1, .25, .5, 1, 2.5}}),
		answers: prometheus.NewCounterVec(prometheus.CounterOpts{Name: "lookup_answers_total", Help: "Where the answer came from."}, []string{"source"}),
	}
	reg.MustRegister(m.requests, m.duration, m.answers,
		prometheus.NewGaugeFunc(prometheus.GaugeOpts{Name: "store_of_record_waiting", Help: "Lookups waiting for or using the store."},
			func() float64 { return float64(store.Waiting()) }))
	for _, c := range []string{"200", "429", "503"} {
		m.requests.WithLabelValues(c)
	}
	return m
}

func (m *apiMetrics) observe(code int, from string, d time.Duration) {
	c := "200"
	switch code {
	case 429:
		c = "429"
	case 503:
		c = "503"
	}
	m.requests.WithLabelValues(c).Inc()
	m.duration.Observe(d.Seconds())
	if from != "" {
		m.answers.WithLabelValues(from).Inc()
	}
}

// TraceOne runs one sampled lookup of a known device and returns its spans.
func (l *Lab) TraceOne(ctx context.Context) (Trace, error) {
	ctx, cancel := context.WithTimeout(ctx, 3*time.Second)
	defer cancel()
	sctx := trace.ContextWithRemoteSpanContext(ctx, sampledParent())
	sctx, span := l.API.tracer.Start(sctx, "POST /v1/lookup")
	id := span.SpanContext().TraceID().String()
	ans, err := l.API.Lookup(sctx, DeviceID(rand.IntN(Devices)), "other")
	span.SetAttributes(attribute.String("answered_from", ans.From))
	span.End()
	if err != nil {
		return Trace{}, err
	}
	l.tp.ForceFlush(ctx)
	t, ok := l.Traces.Get(id)
	if !ok {
		return t, errors.New("the trace was not exported")
	}
	return t, nil
}

func sampledParent() trace.SpanContext {
	var tid trace.TraceID
	var sid trace.SpanID
	crand.Read(tid[:])
	crand.Read(sid[:])
	return trace.NewSpanContext(trace.SpanContextConfig{TraceID: tid, SpanID: sid, TraceFlags: trace.FlagsSampled, Remote: true})
}
