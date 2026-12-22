package main

import (
	"context"
	"errors"
	"fmt"
	"sync"
	"time"

	"github.com/jackc/pgx/v5/pgxpool"
	"github.com/redis/go-redis/v9"
)

const batchSize = 200

const dueQuery = `
SELECT s.member_id, c.price_cents
FROM subscriptions s JOIN communities c ON c.id = s.community_id
WHERE s.status = 'active' AND s.next_renewal_at <= now()
ORDER BY s.next_renewal_at
LIMIT 200`

type options struct {
	Safe       bool `json:"safe"`
	Timeouts   bool `json:"timeouts"`
	TwoWorkers bool `json:"two_workers"`
	Redeliver  bool `json:"redeliver"`
}

type event struct {
	Member int    `json:"member"`
	Text   string `json:"text"`
}

type result struct {
	Run             int64   `json:"run"`
	Due             int     `json:"due"`
	Charges         int     `json:"charges"`
	ChargedTwice    int     `json:"charged_twice"`
	OverchargeCents int     `json:"overcharge_cents"`
	LedgerEntries   int     `json:"ledger_entries"`
	LedgerMatches   bool    `json:"ledger_matches"`
	Millis          int64   `json:"millis"`
	Events          []event `json:"events"`
}

type due struct{ member, price int }

type renewer struct {
	db   *pgxpool.Pool
	rdb  *redis.Client
	proc processor

	mu     sync.Mutex
	events []event
}

func (r *renewer) note(member int, format string, a ...any) {
	r.mu.Lock()
	defer r.mu.Unlock()
	if len(r.events) < 400 {
		r.events = append(r.events, event{member, fmt.Sprintf(format, a...)})
	}
}

func (r *renewer) dueMembers(ctx context.Context) ([]due, error) {
	rows, err := r.db.Query(ctx, dueQuery)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	var out []due
	for rows.Next() {
		var d due
		if err := rows.Scan(&d.member, &d.price); err != nil {
			return nil, err
		}
		out = append(out, d)
	}
	return out, rows.Err()
}

func (r *renewer) run(ctx context.Context, o options) (result, error) {
	start := time.Now()
	r.events = nil
	res := result{}
	if err := r.db.QueryRow(ctx, "INSERT INTO runs DEFAULT VALUES RETURNING id").Scan(&res.Run); err != nil {
		return res, err
	}
	if _, err := r.db.Exec(ctx, "DELETE FROM runs WHERE id <= $1", res.Run-20); err != nil {
		return res, err
	}
	batch, err := r.dueMembers(ctx)
	if err != nil {
		return res, err
	}
	res.Due = len(batch)

	workers := 1
	if o.TwoWorkers {
		workers = 2
	}
	var wg sync.WaitGroup
	errs := make(chan error, workers)
	// Workers meet before each member so the overlap happens on every run.
	turn := newBarrier(workers)
	for w := 1; w <= workers; w++ {
		wg.Add(1)
		go func(w int) {
			defer wg.Done()
			defer turn.leave()
			for i, d := range batch {
				turn.wait()
				var err error
				if o.Safe {
					err = r.chargeSafe(ctx, res.Run, w, i, d, o)
				} else {
					err = r.chargeNaive(ctx, res.Run, w, i, d, o, turn)
				}
				if err != nil {
					errs <- err
					return
				}
			}
		}(w)
	}
	wg.Wait()
	close(errs)
	if err := <-errs; err != nil {
		return res, err
	}
	if err := r.totals(ctx, &res); err != nil {
		return res, err
	}
	res.Millis = time.Since(start).Milliseconds()
	res.Events = r.events
	return res, nil
}

func loseReply(i int, o options) bool { return o.Timeouts && i%8 == 0 }

func (r *renewer) chargeNaive(ctx context.Context, run int64, w, i int, d due, o options, turn *barrier) error {
	var paid bool
	if err := r.db.QueryRow(ctx, "SELECT EXISTS (SELECT 1 FROM ledger WHERE run_id=$1 AND member_id=$2)", run, d.member).Scan(&paid); err != nil {
		return err
	}
	// Both workers have now read "not paid".
	turn.wait()
	if paid {
		return nil
	}
	for attempt := 1; attempt <= 2; attempt++ {
		key := fmt.Sprintf("r%d-m%d-w%d-a%d", run, d.member, w, attempt)
		c, err := r.proc.charge(ctx, run, d.member, d.price, key, attempt == 1 && loseReply(i, o))
		if errors.Is(err, errTimeout) {
			r.note(d.member, "worker %d: no reply from processor, retrying with a new key", w)
			continue
		}
		if err != nil {
			return err
		}
		r.note(d.member, "worker %d: charge %d accepted", w, c.ID)
		for n := 0; n < deliveries(o); n++ {
			if _, err := r.db.Exec(ctx, "INSERT INTO ledger (run_id, member_id, charge_id, amount_cents) VALUES ($1,$2,$3,$4)", run, c.MemberID, c.ID, c.Amount); err != nil {
				return err
			}
			r.note(d.member, "webhook for charge %d written to ledger", c.ID)
		}
		return nil
	}
	return nil
}

func (r *renewer) chargeSafe(ctx context.Context, run int64, w, i int, d due, o options) error {
	lock := fmt.Sprintf("renew:%d:%d", run, d.member)
	won, err := r.rdb.SetNX(ctx, lock, w, 5*time.Minute).Result()
	// If Redis is unavailable, carry on: the database row below still allows one charge.
	if err == nil && !won {
		r.note(d.member, "worker %d: skipped, another worker holds the Redis lease", w)
		return nil
	}
	key := fmt.Sprintf("renew-%d-%d", run, d.member)
	tag, err := r.db.Exec(ctx, "INSERT INTO charge_intents VALUES ($1,$2,$3) ON CONFLICT DO NOTHING", run, d.member, key)
	if err != nil {
		return err
	}
	if tag.RowsAffected() == 0 {
		r.note(d.member, "worker %d: skipped, a charge intent already exists", w)
		return nil
	}
	for attempt := 1; attempt <= 2; attempt++ {
		c, err := r.proc.charge(ctx, run, d.member, d.price, key, attempt == 1 && loseReply(i, o))
		if errors.Is(err, errTimeout) {
			r.note(d.member, "worker %d: no reply from processor, retrying with the same key", w)
			continue
		}
		if err != nil {
			return err
		}
		r.note(d.member, "worker %d: charge %d accepted", w, c.ID)
		for n := 0; n < deliveries(o); n++ {
			applied, err := r.applyWebhook(ctx, run, c)
			if err != nil {
				return err
			}
			if applied {
				r.note(d.member, "webhook for charge %d written to ledger", c.ID)
			} else {
				r.note(d.member, "webhook for charge %d seen before, ignored", c.ID)
			}
		}
		return nil
	}
	return nil
}

func deliveries(o options) int {
	if o.Redeliver {
		return 2
	}
	return 1
}

// applyWebhook records the event and the ledger entry in one transaction.
func (r *renewer) applyWebhook(ctx context.Context, run int64, c charge) (bool, error) {
	tx, err := r.db.Begin(ctx)
	if err != nil {
		return false, err
	}
	defer tx.Rollback(ctx)
	tag, err := tx.Exec(ctx, "INSERT INTO webhook_events VALUES ($1,$2) ON CONFLICT DO NOTHING", run, fmt.Sprintf("charge.succeeded:%d", c.ID))
	if err != nil || tag.RowsAffected() == 0 {
		return false, err
	}
	if _, err := tx.Exec(ctx, "INSERT INTO ledger (run_id, member_id, charge_id, amount_cents) VALUES ($1,$2,$3,$4)", run, c.MemberID, c.ID, c.Amount); err != nil {
		return false, err
	}
	return true, tx.Commit(ctx)
}

func (r *renewer) totals(ctx context.Context, res *result) error {
	err := r.db.QueryRow(ctx, `
		SELECT coalesce(sum(n),0), count(*) FILTER (WHERE n > 1), coalesce(sum(total - one),0)
		FROM (SELECT count(*) n, sum(amount_cents) total, min(amount_cents) one
		      FROM processor_charges WHERE run_id=$1 GROUP BY member_id) m`, res.Run).
		Scan(&res.Charges, &res.ChargedTwice, &res.OverchargeCents)
	if err != nil {
		return err
	}
	var ledgerCents, chargedCents int
	err = r.db.QueryRow(ctx, `
		SELECT count(*), coalesce(sum(amount_cents),0),
		       (SELECT coalesce(sum(amount_cents),0) FROM processor_charges WHERE run_id=$1)
		FROM ledger WHERE run_id=$1`, res.Run).Scan(&res.LedgerEntries, &ledgerCents, &chargedCents)
	res.LedgerMatches = err == nil && ledgerCents == chargedCents && res.LedgerEntries == res.Charges
	return err
}
