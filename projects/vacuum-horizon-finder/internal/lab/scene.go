package lab

import (
	"context"
	"errors"
	"fmt"
	"time"

	"github.com/jackc/pgx/v5"
)

const (
	batchA, batchB, batchC = 12000, 9000, 6000
	trafficRows            = 2000
	trafficLimit           = 10
)

// scene builds the invented incident on real servers. The order of the steps is the incident:
// each holder opens before the rows that it will keep alive are replaced.
func scene(ctx context.Context, s *servers) (held []*pgx.Conn, err error) {
	defer func() {
		if err != nil {
			for _, c := range held {
				closeConn(c)
			}
			held = nil
		}
	}()
	admin, err := s.connect(ctx, primaryPort, "postgres", "lab")
	if err != nil {
		return nil, err
	}
	defer closeConn(admin)
	for _, q := range []string{"CREATE DATABASE shop", "CREATE DATABASE reporting", "CREATE DATABASE billing"} {
		if _, err = admin.Exec(ctx, q); err != nil {
			return nil, err
		}
	}
	billing, err := s.connect(ctx, primaryPort, "billing", "lab")
	if err != nil {
		return nil, err
	}
	_, err = billing.Exec(ctx, `CREATE TABLE decisions (gid text PRIMARY KEY, outcome text NOT NULL);
		INSERT INTO decisions VALUES ('payout-7731', 'commit')`)
	closeConn(billing)
	if err != nil {
		return nil, err
	}
	shop, err := s.connect(ctx, primaryPort, "shop", "lab")
	if err != nil {
		return nil, err
	}
	defer closeConn(shop)

	run := func(sql string) {
		if err == nil {
			_, err = shop.Exec(ctx, sql)
		}
	}
	// Other customers' transactions: each one takes an ID and changes nothing here.
	burn := func(n int) {
		run(fmt.Sprintf("DO $$ BEGIN FOR i IN 1..%d LOOP PERFORM pg_current_xact_id(); COMMIT; END LOOP; END $$", n))
	}
	ship := func(from, rows int) {
		run(fmt.Sprintf("UPDATE orders SET status = 'shipped' WHERE id BETWEEN %d AND %d", from, from+rows-1))
	}
	hold := func(port, db, app string, sql ...string) {
		if err != nil {
			return
		}
		var c *pgx.Conn
		if c, err = s.connect(ctx, port, db, app); err != nil {
			return
		}
		held = append(held, c)
		for _, q := range sql {
			if err == nil {
				_, err = c.Exec(ctx, q)
			}
		}
	}

	run(`CREATE EXTENSION pageinspect; CREATE EXTENSION pg_freespacemap;
		CREATE TABLE orders (id int PRIMARY KEY, status text NOT NULL, total_cents int NOT NULL, note text NOT NULL);
		CREATE TABLE payouts (id int PRIMARY KEY, state text NOT NULL);
		CREATE TABLE carts (id int PRIMARY KEY);
		INSERT INTO payouts VALUES (7731, 'open');
		INSERT INTO orders SELECT g, 'paid', 1000 + g % 9000, repeat('x', 60) FROM generate_series(1, 40000) g`)
	run("VACUUM (ANALYZE) orders")
	run("SELECT pg_create_logical_replication_slot('search_sync', 'pgoutput')")
	hold(primaryPort, "shop", "admin-console", "BEGIN", "SELECT 1")
	burn(800)
	hold(primaryPort, "reporting", "nightly-export", "BEGIN ISOLATION LEVEL REPEATABLE READ", "SELECT count(*) FROM pg_class")
	burn(1500)
	if err != nil {
		return held, err
	}

	if err = s.replayed(ctx, shop); err != nil {
		return held, err
	}
	report, err := s.connect(ctx, replicaPort, "shop", "weekly-report")
	if err != nil {
		return held, err
	}
	go func() { // ends when the query is cancelled or the replica stops
		_, _ = report.Exec(context.Background(), "SELECT count(*), pg_sleep(604800) FROM orders")
		closeConn(report)
	}()
	if err = poll(ctx, func() (bool, error) {
		r, err := s.connect(ctx, replicaPort, "shop", "lab")
		if err != nil {
			return false, err
		}
		defer closeConn(r)
		var xmin string
		err = r.QueryRow(ctx, `SELECT coalesce(max(backend_xmin::text), '') FROM pg_stat_activity
			WHERE application_name = 'weekly-report' AND wait_event = 'PgSleep'`).Scan(&xmin)
		if err != nil || xmin == "" {
			return false, err
		}
		var ok bool
		err = shop.QueryRow(ctx, "SELECT coalesce(xmin::text = $1, false) FROM pg_replication_slots WHERE slot_name = 'replica_1'", xmin).Scan(&ok)
		return ok, err
	}); err != nil {
		return held, fmt.Errorf("the replica's report did not reach the primary: %w", err)
	}

	burn(1200)
	ship(1, batchA)
	burn(1200)
	hold(primaryPort, "shop", "payout-service", "BEGIN", "UPDATE payouts SET state = 'paid' WHERE id = 7731", "PREPARE TRANSACTION 'payout-7731'")
	burn(900)
	ship(1+batchA, batchB)
	burn(900)
	hold(primaryPort, "shop", "checkout-worker", "BEGIN", "INSERT INTO carts VALUES (1)")
	burn(600)
	ship(1+batchA+batchB, batchC)
	burn(600)
	return held, err
}

// replayed waits until the replica has applied everything the primary has logged so far. It asks for
// the insert position: a commit that changed no data is not flushed at once, and the written
// position would miss it.
func (s *servers) replayed(ctx context.Context, primary *pgx.Conn) error {
	var lsn string
	if err := primary.QueryRow(ctx, "SELECT pg_current_wal_insert_lsn()::text").Scan(&lsn); err != nil {
		return err
	}
	return poll(ctx, func() (bool, error) {
		var ok bool
		err := primary.QueryRow(ctx, "SELECT coalesce(bool_or(replay_lsn >= $1::text::pg_lsn), false) FROM pg_stat_replication", lsn).Scan(&ok)
		return ok, err
	})
}

var errTimeout = errors.New("timed out")

func poll(ctx context.Context, done func() (bool, error)) error {
	for {
		ok, err := done()
		if ok || err != nil {
			return err
		}
		select {
		case <-ctx.Done():
			return errTimeout
		case <-time.After(60 * time.Millisecond):
		}
	}
}

func closeConn(c *pgx.Conn) {
	ctx, cancel := context.WithTimeout(context.Background(), time.Second)
	defer cancel()
	_ = c.Close(ctx)
}
