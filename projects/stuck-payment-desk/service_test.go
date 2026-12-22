package main

import (
	"cmp"
	"context"
	"encoding/json"
	"os"
	"sync"
	"testing"
)

func setup(t *testing.T) *API {
	t.Helper()
	dsn := os.Getenv("MYSQL_DSN")
	if dsn == "" {
		t.Fatal("set MYSQL_DSN (and REDIS_URL): these tests run against real MySQL and Redis")
	}
	s, err := open(context.Background(), dsn, cmp.Or(os.Getenv("REDIS_URL"), "redis://127.0.0.1:6379"))
	if err != nil {
		t.Fatal(err)
	}
	a := NewAPI(s)
	if err := a.Reset(context.Background()); err != nil {
		t.Fatal(err)
	}
	return a
}

func pay(t *testing.T, a *API, key string, in Request) (int, map[string]any) {
	t.Helper()
	body, _ := json.Marshal(in)
	return a.call(context.Background(), "/v1/payments", body, map[string]string{"Idempotency-Key": key})
}

func code(out map[string]any) any {
	e, _ := out["error"].(map[string]any)
	return e["code"]
}

func summary(t *testing.T, a *API) Summary {
	t.Helper()
	s, err := a.Summarise(context.Background())
	if err != nil {
		t.Fatal(err)
	}
	if s.Debits != s.Credits {
		t.Fatalf("ledger does not balance: %+v", s)
	}
	return s
}

func TestTimeoutThenInquiryChargesOnce(t *testing.T) {
	a := setup(t)
	before := summary(t, a)
	in := Request{"T-1", "wallet", 200_000, "timeout_after_charge"}
	_, first := pay(t, a, "k1", in)
	if first["status"] != stAwaitingProvider {
		t.Fatalf("status %v", first["status"])
	}
	status, again := pay(t, a, "k1", in)
	if status != 200 || again["id"] != first["id"] || again["replayed"] != true {
		t.Fatalf("retry: %d %v", status, again)
	}
	id := first["id"].(string)
	for range 2 {
		a.call(context.Background(), "/v1/payments/"+id+"/inquiry", nil, nil)
	}
	after := summary(t, a)
	if after.Debits-before.Debits != 200_000 || after.ChargedTwice != 0 {
		t.Fatalf("posted %d, twice %d", after.Debits-before.Debits, after.ChargedTwice)
	}
}

func TestLostRequestFailsWithoutPosting(t *testing.T) {
	a := setup(t)
	_, p := pay(t, a, "k1", Request{"T-2", "card", 100_000, "lost_before_charge"})
	got, err := a.s.Inquire(context.Background(), p["id"].(string), "req_test")
	if err != nil || got.Status != stFailed {
		t.Fatalf("%v %v", got.Status, err)
	}
}

func TestConcurrentRetriesMakeOnePayment(t *testing.T) {
	a := setup(t)
	before := summary(t, a)
	var wg sync.WaitGroup
	for range 20 {
		wg.Add(1)
		go func() {
			defer wg.Done()
			if status, out := pay(t, a, "same", Request{"T-3", "card", 100_000, ""}); status != 200 && status != 201 && status != 409 {
				t.Errorf("%d %v", status, out)
			}
		}()
	}
	wg.Wait()
	after := summary(t, a)
	if after.Payments-before.Payments != 1 || after.Debits-before.Debits != 100_000 || after.ChargedTwice != 0 {
		t.Fatalf("%+v -> %+v", before, after)
	}
}

func TestKeyReuseAndLimitsExplainThemselves(t *testing.T) {
	a := setup(t)
	pay(t, a, "k1", Request{"T-4", "card", 100_000, ""})
	if status, out := pay(t, a, "k1", Request{"T-4", "card", 200_000, ""}); status != 422 || code(out) != "idempotency_key_reused" {
		t.Fatalf("%d %v", status, out)
	}
	if status, out := pay(t, a, "k2", Request{"T-5", "wallet", 6_000_000, ""}); status != 400 || code(out) != "amount_over_method_limit" {
		t.Fatalf("%d %v", status, out)
	}
	if status, out := pay(t, a, "", Request{"T-6", "card", 100_000, ""}); status != 400 || code(out) != "idempotency_key_required" {
		t.Fatalf("%d %v", status, out)
	}
}

func TestSlowFraudVendorPolicy(t *testing.T) {
	a := setup(t)
	if _, out := pay(t, a, "small", Request{"T-7", "card", failOpenPaisa, "fraud_vendor_slow"}); out["status"] != stSucceeded {
		t.Fatalf("small: %v", out["status"])
	}
	_, held := pay(t, a, "big", Request{"T-8", "card", failOpenPaisa + 1, "fraud_vendor_slow"})
	if held["status"] != stReview {
		t.Fatalf("big: %v", held["status"])
	}
	id := held["id"].(string)
	var wg sync.WaitGroup
	for range 5 {
		wg.Add(1)
		go func() {
			defer wg.Done()
			_, _ = a.s.Review(context.Background(), id, "req_test", true)
		}()
	}
	wg.Wait()
	var charges int
	if err := a.s.db.QueryRow("SELECT COUNT(*) FROM provider_charges WHERE payment_id=?", id).Scan(&charges); err != nil || charges != 1 {
		t.Fatalf("charges %d %v", charges, err)
	}
}

func TestWebhookAppliesOnceAndNeedsSignature(t *testing.T) {
	a := setup(t)
	before := summary(t, a)
	_, p := pay(t, a, "k1", Request{"T-9", "bank_transfer", 700_000, ""})
	if p["status"] != stAwaitingCustomer {
		t.Fatalf("status %v", p["status"])
	}
	id := p["id"].(string)
	if status, out := a.call(context.Background(), "/v1/webhooks/provider", []byte(`{}`), map[string]string{"X-Signature": "no"}); status != 401 {
		t.Fatalf("%d %v", status, out)
	}
	_, out := a.call(context.Background(), "/demo/payments/"+id+"/notify", nil, nil)
	if d, _ := out["deliveries"].([]any); len(d) != 2 || d[0] != "applied" || d[1] != "duplicate" {
		t.Fatalf("%v", out)
	}
	if got := summary(t, a).Debits - before.Debits; got != 700_000 {
		t.Fatalf("posted %d", got)
	}
	// A late decline cannot undo a success.
	if res, err := a.s.Webhook(context.Background(), "req_test", "evt_late", id, declined); err != nil || res != "ignored" {
		t.Fatalf("%s %v", res, err)
	}
}

func TestBurst(t *testing.T) {
	a := setup(t)
	res, err := a.Burst(context.Background(), 100)
	if err != nil || res.Created != 100 || res.Errors != 0 || res.Requests != 125 || res.ChargedTwice != 0 {
		t.Fatalf("%+v %v", res, err)
	}
	summary(t, a)
}
