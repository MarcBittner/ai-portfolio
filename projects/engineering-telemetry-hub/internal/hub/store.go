package hub

import (
	"context"
	"errors"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
)

const schema = `
CREATE TABLE IF NOT EXISTS runs (
  id bigserial PRIMARY KEY,
  service text NOT NULL, env text NOT NULL, release text NOT NULL, commit_sha text NOT NULL,
  ci_run text NOT NULL, attempt int NOT NULL, started_at timestamptz NOT NULL,
  UNIQUE (service, ci_run, attempt)
);
CREATE INDEX IF NOT EXISTS runs_started ON runs (started_at);
CREATE TABLE IF NOT EXISTS results (
  run_id bigint NOT NULL REFERENCES runs ON DELETE CASCADE,
  suite text NOT NULL, name text NOT NULL, status text NOT NULL, duration_ms int NOT NULL,
  PRIMARY KEY (run_id, suite, name)
);
CREATE TABLE IF NOT EXISTS test_daily (
  day date NOT NULL, service text NOT NULL, suite text NOT NULL, name text NOT NULL,
  passed int NOT NULL, failed int NOT NULL, skipped int NOT NULL, total_ms bigint NOT NULL,
  PRIMARY KEY (day, service, suite, name)
);
CREATE TABLE IF NOT EXISTS samples (
  service text NOT NULL, env text NOT NULL, metric text NOT NULL,
  at timestamptz NOT NULL, value double precision NOT NULL,
  PRIMARY KEY (service, env, metric, at)
);`

// The demo is public, so stored runs are capped as well as aged out.
const maxRuns = 1500

type Store struct{ db *pgxpool.Pool }

func Open(ctx context.Context, url string) (*Store, error) {
	db, err := pgxpool.New(ctx, url)
	if err != nil {
		return nil, err
	}
	if _, err := db.Exec(ctx, schema); err != nil {
		db.Close()
		return nil, err
	}
	return &Store{db}, nil
}

func (s *Store) Close() { s.db.Close() }

func (s *Store) Ping(ctx context.Context) error { return s.db.Ping(ctx) }

func insertRun(ctx context.Context, tx pgx.Tx, r Run) (int64, bool, error) {
	var id int64
	err := tx.QueryRow(ctx, `INSERT INTO runs (service, env, release, commit_sha, ci_run, attempt, started_at)
		VALUES ($1,$2,$3,$4,$5,$6,$7) ON CONFLICT (service, ci_run, attempt) DO NOTHING RETURNING id`,
		r.Service, r.Env, r.Release, r.Commit, r.CIRun, r.Attempt, r.Started).Scan(&id)
	if errors.Is(err, pgx.ErrNoRows) {
		return 0, true, nil
	}
	if err != nil {
		return 0, false, err
	}
	batch := &pgx.Batch{}
	day := r.Started.UTC().Format("2006-01-02")
	for _, c := range r.Cases {
		batch.Queue(`INSERT INTO results VALUES ($1,$2,$3,$4,$5)`, id, c.Suite, c.Name, c.Status, c.DurationMS)
		n := map[string]int{c.Status: 1}
		batch.Queue(`INSERT INTO test_daily VALUES ($1,$2,$3,$4,$5,$6,$7,$8)
			ON CONFLICT (day, service, suite, name) DO UPDATE SET passed = test_daily.passed + excluded.passed,
			failed = test_daily.failed + excluded.failed, skipped = test_daily.skipped + excluded.skipped,
			total_ms = test_daily.total_ms + excluded.total_ms`,
			day, r.Service, c.Suite, c.Name, n["passed"], n["failed"], n["skipped"], c.DurationMS)
	}
	if err := tx.SendBatch(ctx, batch).Close(); err != nil {
		return 0, false, err
	}
	return id, false, nil
}

// Ingest stores a run and its daily rollup in one transaction. A repeat of the
// same service, CI run and attempt changes nothing.
func (s *Store) Ingest(ctx context.Context, r Run) (id int64, duplicate bool, err error) {
	err = pgx.BeginFunc(ctx, s.db, func(tx pgx.Tx) error {
		id, duplicate, err = insertRun(ctx, tx, r)
		return err
	})
	if err == nil && !duplicate {
		_, err = s.db.Exec(ctx, `DELETE FROM runs WHERE id <= (SELECT id FROM runs ORDER BY id DESC OFFSET $1 LIMIT 1)`, maxRuns)
	}
	return id, duplicate, err
}

func (s *Store) AddSamples(ctx context.Context, samples []Sample) error {
	batch := &pgx.Batch{}
	for _, p := range samples {
		batch.Queue(`INSERT INTO samples VALUES ($1,$2,$3,$4,$5) ON CONFLICT DO NOTHING`, p.Service, p.Env, p.Metric, p.At, p.Value)
	}
	batch.Queue(`DELETE FROM samples s WHERE at < (SELECT at FROM samples k WHERE k.service = s.service
		AND k.env = s.env AND k.metric = s.metric ORDER BY at DESC OFFSET 199 LIMIT 1)`)
	return s.db.SendBatch(ctx, batch).Close()
}

// Purge drops raw results past retention. The daily rollups stay.
func (s *Store) Purge(ctx context.Context, before time.Time) (int64, error) {
	tag, err := s.db.Exec(ctx, `DELETE FROM runs WHERE started_at < $1`, before)
	return tag.RowsAffected(), err
}

func (s *Store) Results(ctx context.Context) ([]Result, error) {
	rows, err := s.db.Query(ctx, `SELECT r.service, t.suite, t.name, r.release, r.commit_sha, t.status, t.duration_ms, r.started_at
		FROM results t JOIN runs r ON r.id = t.run_id ORDER BY r.started_at, r.attempt, r.id`)
	if err != nil {
		return nil, err
	}
	return pgx.CollectRows(rows, pgx.RowToStructByPos[Result])
}

func (s *Store) Samples(ctx context.Context) ([]Sample, error) {
	rows, err := s.db.Query(ctx, `SELECT service, env, metric, value, at FROM samples ORDER BY service, env, metric, at`)
	if err != nil {
		return nil, err
	}
	return pgx.CollectRows(rows, pgx.RowToStructByPos[Sample])
}

type Day struct {
	Day    time.Time `json:"day"`
	Passed int64     `json:"passed"`
	Failed int64     `json:"failed"`
}

func (s *Store) Daily(ctx context.Context) ([]Day, error) {
	rows, err := s.db.Query(ctx, `SELECT day, sum(passed)::bigint, sum(failed)::bigint FROM test_daily GROUP BY day ORDER BY day`)
	if err != nil {
		return nil, err
	}
	return pgx.CollectRows(rows, pgx.RowToStructByPos[Day])
}

// Reset replaces everything with the given data in one transaction, so a
// reader never sees an empty board.
func (s *Store) Reset(ctx context.Context, runs []Run, samples []Sample) error {
	return pgx.BeginFunc(ctx, s.db, func(tx pgx.Tx) error {
		if _, err := tx.Exec(ctx, `TRUNCATE runs, results, test_daily, samples RESTART IDENTITY`); err != nil {
			return err
		}
		for _, r := range runs {
			if _, _, err := insertRun(ctx, tx, r); err != nil {
				return err
			}
		}
		batch := &pgx.Batch{}
		for _, p := range samples {
			batch.Queue(`INSERT INTO samples VALUES ($1,$2,$3,$4,$5)`, p.Service, p.Env, p.Metric, p.At, p.Value)
		}
		return tx.SendBatch(ctx, batch).Close()
	})
}
