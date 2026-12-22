package main

import (
	"context"
	"net/http/httptest"
	"os"
	"strings"
	"testing"

	"github.com/jackc/pgx/v5/pgxpool"
	"github.com/redis/go-redis/v9"
)

func services(t *testing.T) (*pgxpool.Pool, *redis.Client) {
	t.Helper()
	dsn, rurl := os.Getenv("DATABASE_URL"), os.Getenv("REDIS_URL")
	if dsn == "" || rurl == "" {
		t.Skip("DATABASE_URL and REDIS_URL not set")
	}
	db, err := pgxpool.New(context.Background(), dsn)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(db.Close)
	if err := setup(context.Background(), db); err != nil {
		t.Fatal(err)
	}
	o, err := redis.ParseURL(rurl)
	if err != nil {
		t.Fatal(err)
	}
	rdb := redis.NewClient(o)
	t.Cleanup(func() { rdb.Close() })
	return db, rdb
}

func renew(t *testing.T, db *pgxpool.Pool, rdb *redis.Client, o options) result {
	t.Helper()
	res, err := (&renewer{db: db, rdb: rdb, proc: processor{db}}).run(context.Background(), o)
	if err != nil {
		t.Fatal(err)
	}
	return res
}

var allFaults = options{Timeouts: true, TwoWorkers: true, Redeliver: true}

func TestSafeRunChargesEveryMemberOnce(t *testing.T) {
	db, rdb := services(t)
	o := allFaults
	o.Safe = true
	res := renew(t, db, rdb, o)
	if res.Due != batchSize || res.Charges != batchSize || res.ChargedTwice != 0 || !res.LedgerMatches {
		t.Fatalf("%+v", res)
	}
}

func TestSafeRunHoldsWithoutRedis(t *testing.T) {
	db, _ := services(t)
	dead := redis.NewClient(&redis.Options{})
	dead.Close()
	o := allFaults
	o.Safe = true
	res := renew(t, db, dead, o)
	if res.Charges != batchSize || res.ChargedTwice != 0 || !res.LedgerMatches {
		t.Fatalf("%+v", res)
	}
}

func TestNaiveRunDoubleCharges(t *testing.T) {
	db, rdb := services(t)
	res := renew(t, db, rdb, allFaults)
	if res.ChargedTwice != batchSize || res.OverchargeCents == 0 || res.LedgerMatches {
		t.Fatalf("%+v", res)
	}
}

func TestLostReplyAloneDoubleChargesOnlyWithANewKey(t *testing.T) {
	db, rdb := services(t)
	naive := renew(t, db, rdb, options{Timeouts: true})
	safe := renew(t, db, rdb, options{Timeouts: true, Safe: true})
	if naive.ChargedTwice != batchSize/8 || safe.ChargedTwice != 0 {
		t.Fatalf("naive %d safe %d", naive.ChargedTwice, safe.ChargedTwice)
	}
}

func TestIndexReadsFewerPagesAndSurvives(t *testing.T) {
	db, _ := services(t)
	for i := 0; i < 2; i++ {
		c, err := compare(context.Background(), db)
		if err != nil {
			t.Fatal(err)
		}
		if c.With.Pages >= c.Without.Pages || !strings.Contains(strings.Join(c.With.Lines, "\n"), "subscriptions_due") {
			t.Fatalf("with %d pages, without %d: %v", c.With.Pages, c.Without.Pages, c.With.Lines)
		}
	}
}

func TestHTTP(t *testing.T) {
	db, rdb := services(t)
	h := handler(db, rdb)
	for _, tc := range []struct {
		method, path, body, want string
		code                     int
	}{
		{"GET", "/health", "", `"status":"ok"`, 200},
		{"GET", "/", "", "Run renewals", 200},
		{"POST", "/api/run", `{"safe":true}`, `"charged_twice":0`, 200},
		{"POST", "/api/run", `nonsense`, "bad request", 400},
	} {
		rec := httptest.NewRecorder()
		h.ServeHTTP(rec, httptest.NewRequest(tc.method, tc.path, strings.NewReader(tc.body)))
		if rec.Code != tc.code || !strings.Contains(rec.Body.String(), tc.want) {
			t.Errorf("%s %s: %d %.200s (want %d %q)", tc.method, tc.path, rec.Code, rec.Body, tc.code, tc.want)
		}
	}
}
