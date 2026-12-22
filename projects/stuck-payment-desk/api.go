package main

import (
	"context"
	"crypto/hmac"
	"crypto/sha256"
	"embed"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"io/fs"
	"log"
	"net/http"
	"net/http/httptest"
	"slices"
	"strings"
	"sync"
	"time"
)

//go:embed web
var webFiles embed.FS

const (
	maxPayments = 3000
	requestLog  = "requests"
)

type ctxKey struct{}

type API struct {
	s      *Service
	secret []byte
	mux    *http.ServeMux
	burst  sync.Mutex
}

type reply func(*http.Request) (int, any, error)

func NewAPI(s *Service) *API {
	a := &API{s: s, secret: []byte(newID("whsec_")), mux: http.NewServeMux()}
	static, _ := fs.Sub(webFiles, "web")
	a.mux.Handle("GET /", http.FileServerFS(static))
	a.mux.HandleFunc("GET /health", func(w http.ResponseWriter, r *http.Request) {
		if s.db.PingContext(r.Context()) != nil || s.rdb.Ping(r.Context()).Err() != nil {
			http.Error(w, "database or redis down", http.StatusServiceUnavailable)
			return
		}
		fmt.Fprint(w, "ok")
	})
	for pattern, h := range map[string]reply{
		"GET /v1/methods":                 a.listMethods,
		"GET /v1/payments":                a.listPayments,
		"POST /v1/payments":               a.createPayment,
		"GET /v1/payments/{id}":           a.getPayment,
		"POST /v1/payments/{id}/inquiry":  a.inquire,
		"POST /v1/payments/{id}/review":   a.review,
		"POST /v1/webhooks/provider":      a.webhook,
		"GET /v1/requests":                a.requests,
		"GET /demo/summary":               a.summary,
		"POST /demo/payments/{id}/notify": a.notify,
		"POST /demo/burst":                a.runBurst,
		"POST /demo/reset":                a.reset,
	} {
		a.mux.HandleFunc(pattern, a.wrap(h))
	}
	return a
}

func (a *API) ServeHTTP(w http.ResponseWriter, r *http.Request) { a.mux.ServeHTTP(w, r) }

func reqID(r *http.Request) string { id, _ := r.Context().Value(ctxKey{}).(string); return id }

func (a *API) wrap(h reply) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		start, id := time.Now(), newID("req_")
		r = r.WithContext(context.WithValue(r.Context(), ctxKey{}, id))
		r.Body = http.MaxBytesReader(w, r.Body, 4096)
		status, body, err := h(r)
		code := ""
		if err != nil {
			var ae *APIError
			if !errors.As(err, &ae) {
				log.Printf("%s %s %s: %v", id, r.Method, r.URL.Path, err)
				ae = apiErr(500, "internal_error", "Something failed on our side.", "Retry with the same Idempotency-Key.")
			}
			status, code = ae.Status, ae.Code
			body = map[string]any{"error": map[string]string{"code": ae.Code, "message": ae.Message, "hint": ae.Hint, "request_id": id}}
		}
		w.Header().Set("Content-Type", "application/json")
		w.Header().Set("Request-Id", id)
		if p, ok := body.(replayedPayment); ok && p.Replayed {
			w.Header().Set("Idempotent-Replay", "true")
		}
		w.WriteHeader(status)
		_ = json.NewEncoder(w).Encode(body)
		if r.Method == http.MethodPost && !strings.HasPrefix(r.URL.Path, "/demo/") && r.Header.Get("X-Burst") == "" {
			line, _ := json.Marshal(map[string]any{"request_id": id, "call": r.Method + " " + r.URL.Path, "status": status, "code": code, "ms": time.Since(start).Milliseconds()})
			ctx := context.WithoutCancel(r.Context())
			a.s.rdb.LPush(ctx, requestLog, line)
			a.s.rdb.LTrim(ctx, requestLog, 0, 29)
		}
	}
}

func decode(r *http.Request, v any) error {
	d := json.NewDecoder(r.Body)
	d.DisallowUnknownFields()
	if err := d.Decode(v); err != nil {
		return apiErr(400, "invalid_json", "The request body is not valid: "+err.Error(), "Send JSON with the documented field names.")
	}
	return nil
}

func (a *API) listMethods(*http.Request) (int, any, error) {
	out := []MethodInfo{}
	for _, m := range a.s.methods {
		out = append(out, m.Info())
	}
	return 200, out, nil
}

func (a *API) listPayments(r *http.Request) (int, any, error) {
	rows, err := a.s.db.QueryContext(r.Context(), selectPayment+
		"ORDER BY status IN ('awaiting_provider','in_review','awaiting_customer') DESC, order_ref LIKE 'ORD-10%' DESC, created DESC LIMIT 25")
	if err != nil {
		return 0, nil, err
	}
	defer rows.Close()
	out := []Payment{}
	for rows.Next() {
		p, err := scanPayment(rows)
		if err != nil {
			return 0, nil, err
		}
		out = append(out, p)
	}
	return 200, out, rows.Err()
}

type replayedPayment struct {
	Payment
	Replayed bool `json:"replayed"`
}

func (a *API) createPayment(r *http.Request) (int, any, error) {
	var in Request
	if err := decode(r, &in); err != nil {
		return 0, nil, err
	}
	if err := a.room(r.Context()); err != nil {
		return 0, nil, err
	}
	p, replayed, err := a.s.Create(r.Context(), r.Header.Get("Idempotency-Key"), reqID(r), in)
	status := 201
	if replayed {
		status = 200
	}
	return status, replayedPayment{p, replayed}, err
}

func (a *API) room(ctx context.Context) error {
	var n int
	if err := a.s.db.QueryRowContext(ctx, "SELECT COUNT(*) FROM payments").Scan(&n); err != nil {
		return err
	}
	if n >= maxPayments {
		return apiErr(429, "demo_full", "The demo holds as many payments as it keeps.", "Press Reset sample data.")
	}
	return nil
}

type event struct {
	At        time.Time `json:"at"`
	RequestID string    `json:"request_id"`
	Detail    string    `json:"detail"`
}

func (a *API) getPayment(r *http.Request) (int, any, error) {
	p, err := a.s.Get(r.Context(), r.PathValue("id"))
	if err != nil {
		return 0, nil, err
	}
	rows, err := a.s.db.QueryContext(r.Context(), "SELECT at, request_id, detail FROM events WHERE payment_id=? ORDER BY id DESC LIMIT 40", p.ID)
	if err != nil {
		return 0, nil, err
	}
	defer rows.Close()
	ev := []event{}
	for rows.Next() {
		var e event
		if err := rows.Scan(&e.At, &e.RequestID, &e.Detail); err != nil {
			return 0, nil, err
		}
		ev = append(ev, e)
	}
	slices.Reverse(ev)
	return 200, map[string]any{"payment": p, "events": ev}, rows.Err()
}

func (a *API) inquire(r *http.Request) (int, any, error) {
	p, err := a.s.Inquire(r.Context(), r.PathValue("id"), reqID(r))
	return 200, p, err
}

func (a *API) review(r *http.Request) (int, any, error) {
	var in struct {
		Approve bool `json:"approve"`
	}
	if err := decode(r, &in); err != nil {
		return 0, nil, err
	}
	p, err := a.s.Review(r.Context(), r.PathValue("id"), reqID(r), in.Approve)
	return 200, p, err
}

type notification struct {
	EventID   string `json:"event_id"`
	PaymentID string `json:"payment_id"`
	Outcome   string `json:"outcome"`
}

func (a *API) sign(body []byte) string {
	m := hmac.New(sha256.New, a.secret)
	m.Write(body)
	return hex.EncodeToString(m.Sum(nil))
}

func (a *API) webhook(r *http.Request) (int, any, error) {
	body, err := io.ReadAll(r.Body)
	if err != nil || !hmac.Equal([]byte(r.Header.Get("X-Signature")), []byte(a.sign(body))) {
		return 0, nil, apiErr(401, "bad_signature", "The webhook signature does not match the body.", "Sign the raw body with HMAC-SHA256 and send it in X-Signature.")
	}
	var in notification
	if err := json.Unmarshal(body, &in); err != nil {
		return 0, nil, apiErr(400, "invalid_json", "Webhook body is not JSON.", "Send event_id, payment_id and outcome.")
	}
	result, err := a.s.Webhook(r.Context(), reqID(r), in.EventID, in.PaymentID, in.Outcome)
	return 200, map[string]string{"result": result}, err
}

func (a *API) call(ctx context.Context, path string, body []byte, header map[string]string) (int, map[string]any) {
	req := httptest.NewRequest(http.MethodPost, path, strings.NewReader(string(body))).WithContext(ctx)
	for k, v := range header {
		req.Header.Set(k, v)
	}
	w := httptest.NewRecorder()
	a.ServeHTTP(w, req)
	out := map[string]any{}
	_ = json.Unmarshal(w.Body.Bytes(), &out)
	return w.Code, out
}

// notify plays the provider: the same signed event is delivered twice through the public webhook.
func (a *API) notify(r *http.Request) (int, any, error) {
	id := r.PathValue("id")
	body, _ := json.Marshal(notification{EventID: "evt_" + id, PaymentID: id, Outcome: approved})
	results := []any{}
	for range 2 {
		status, out := a.call(r.Context(), "/v1/webhooks/provider", body, map[string]string{"X-Signature": a.sign(body)})
		if status != 200 {
			return status, out, nil
		}
		results = append(results, out["result"])
	}
	return 200, map[string]any{"deliveries": results}, nil
}

func (a *API) requests(r *http.Request) (int, any, error) {
	lines, err := a.s.rdb.LRange(r.Context(), requestLog, 0, 11).Result()
	out := []json.RawMessage{}
	for _, l := range lines {
		out = append(out, json.RawMessage(l))
	}
	return 200, out, err
}

type Summary struct {
	Payments     int   `json:"payments"`
	Attention    int   `json:"needs_attention"`
	Succeeded    int   `json:"succeeded"`
	Collected    int64 `json:"collected_paisa"`
	Debits       int64 `json:"ledger_debits"`
	Credits      int64 `json:"ledger_credits"`
	ChargedTwice int   `json:"orders_charged_twice"`
	Unposted     int   `json:"charged_but_not_posted"`
}

func (a *API) Summarise(ctx context.Context) (Summary, error) {
	var s Summary
	for _, q := range []struct {
		sql string
		dst []any
	}{
		{"SELECT COUNT(*), COALESCE(SUM(status IN ('awaiting_provider','in_review','awaiting_customer')),0), COALESCE(SUM(status='succeeded'),0) FROM payments", []any{&s.Payments, &s.Attention, &s.Succeeded}},
		{"SELECT COALESCE(SUM(debit),0), COALESCE(SUM(credit),0) FROM ledger", []any{&s.Debits, &s.Credits}},
		{"SELECT COUNT(*) FROM (SELECT order_ref FROM provider_charges WHERE outcome='approved' GROUP BY order_ref HAVING COUNT(*)>1) d", []any{&s.ChargedTwice}},
		{"SELECT COUNT(*) FROM provider_charges c JOIN payments p ON p.id=c.payment_id WHERE c.outcome='approved' AND p.status<>'succeeded'", []any{&s.Unposted}},
	} {
		if err := a.s.db.QueryRowContext(ctx, q.sql).Scan(q.dst...); err != nil {
			return s, err
		}
	}
	s.Collected = s.Debits
	return s, nil
}

func (a *API) summary(r *http.Request) (int, any, error) {
	s, err := a.Summarise(r.Context())
	return 200, s, err
}

type BurstResult struct {
	Orders       int   `json:"orders"`
	Requests     int   `json:"requests"`
	Created      int   `json:"created"`
	Replayed     int   `json:"replayed"`
	InProgress   int   `json:"turned_away_in_progress"`
	Errors       int   `json:"errors"`
	P95Ms        int64 `json:"p95_ms"`
	ElapsedMs    int64 `json:"elapsed_ms"`
	ChargedTwice int   `json:"orders_charged_twice"`
}

// Burst sends every fourth order twice at the same moment, as an impatient client would.
func (a *API) Burst(ctx context.Context, orders int) (BurstResult, error) {
	res := BurstResult{Orders: orders}
	var (
		mu    sync.Mutex
		wg    sync.WaitGroup
		times []int64
		slots = make(chan struct{}, 8)
		batch = newID("")[:6]
		start = time.Now()
	)
	for i := range orders {
		copies := 1
		if i%4 == 0 {
			copies = 2
		}
		key := fmt.Sprintf("burst-%s-%d", batch, i)
		body, _ := json.Marshal(Request{OrderRef: "LOAD-" + batch + "-" + fmt.Sprint(i), Method: a.s.methods[i%2].Info().ID, Amount: 10000 + int64(i)*100})
		slots <- struct{}{}
		var pair sync.WaitGroup
		for range copies {
			wg.Add(1)
			pair.Add(1)
			go func() {
				defer wg.Done()
				defer pair.Done()
				t := time.Now()
				status, _ := a.call(ctx, "/v1/payments", body, map[string]string{"Idempotency-Key": key, "X-Burst": "1"})
				mu.Lock()
				defer mu.Unlock()
				times = append(times, time.Since(t).Milliseconds())
				switch status {
				case 201:
					res.Created++
				case 200:
					res.Replayed++
				case 409:
					res.InProgress++
				default:
					res.Errors++
				}
			}()
		}
		go func() { pair.Wait(); <-slots }()
	}
	wg.Wait()
	slices.Sort(times)
	res.Requests, res.ElapsedMs = len(times), time.Since(start).Milliseconds()
	if len(times) > 0 {
		res.P95Ms = times[(len(times)-1)*95/100]
	}
	s, err := a.Summarise(ctx)
	res.ChargedTwice = s.ChargedTwice
	return res, err
}

func (a *API) runBurst(r *http.Request) (int, any, error) {
	if !a.burst.TryLock() {
		return 0, nil, apiErr(409, "burst_running", "A load run is already going.", "Wait a few seconds.")
	}
	defer a.burst.Unlock()
	if err := a.room(r.Context()); err != nil {
		return 0, nil, err
	}
	res, err := a.Burst(r.Context(), 200)
	return 200, res, err
}

func (a *API) Reset(ctx context.Context) error {
	for _, t := range tables {
		if _, err := a.s.db.ExecContext(ctx, "TRUNCATE TABLE "+t); err != nil {
			return err
		}
	}
	if err := a.s.rdb.FlushDB(ctx).Err(); err != nil {
		return err
	}
	for i, in := range []Request{
		{"ORD-1041", "card", 320_000, "approved"},
		{"ORD-1042", "wallet", 1_250_000, "timeout_after_charge"},
		{"ORD-1043", "card", 8_900_000, "fraud_vendor_slow"},
		{"ORD-1044", "bank_transfer", 4_500_000, "approved"},
		{"ORD-1045", "wallet", 99_000, "lost_before_charge"},
		{"ORD-1046", "card", 150_000, "declined"},
		{"ORD-1047", "card", 640_000, "fraud_high_risk"},
	} {
		body, _ := json.Marshal(in)
		if status, out := a.call(ctx, "/v1/payments", body, map[string]string{"Idempotency-Key": fmt.Sprintf("seed-%d", i)}); status != 201 {
			return fmt.Errorf("seed %s: %d %v", in.OrderRef, status, out)
		}
	}
	return nil
}

func (a *API) reset(r *http.Request) (int, any, error) {
	if !a.burst.TryLock() {
		return 0, nil, apiErr(409, "burst_running", "A load run is going.", "Reset when it has finished.")
	}
	defer a.burst.Unlock()
	return 200, map[string]bool{"reset": true}, a.Reset(context.WithoutCancel(r.Context()))
}
