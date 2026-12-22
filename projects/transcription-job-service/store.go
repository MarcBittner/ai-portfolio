package main

import (
	"context"
	"errors"
	"fmt"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
)

const schema = `
CREATE TABLE IF NOT EXISTS jobs (
  id bigserial PRIMARY KEY,
  idem_key text NOT NULL UNIQUE,
  customer text NOT NULL,
  file text NOT NULL,
  minutes int NOT NULL CHECK (minutes > 0),
  fault text NOT NULL DEFAULT '',
  state text NOT NULL DEFAULT 'queued' CHECK (state IN ('queued','running','done','dead')),
  attempts int NOT NULL DEFAULT 0,
  fence bigint NOT NULL DEFAULT 0,
  worker int NOT NULL DEFAULT 0,
  error text NOT NULL DEFAULT '',
  run_after timestamptz NOT NULL DEFAULT now(),
  lease_until timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  finished_at timestamptz
);
CREATE INDEX IF NOT EXISTS jobs_claim ON jobs (id) WHERE state IN ('queued','running');
CREATE TABLE IF NOT EXISTS segments (
  job_id bigint NOT NULL REFERENCES jobs ON DELETE CASCADE,
  seq int NOT NULL,
  start_sec int NOT NULL,
  body text NOT NULL,
  PRIMARY KEY (job_id, seq)
);
CREATE TABLE IF NOT EXISTS events (
  id bigserial PRIMARY KEY,
  job_id bigint NOT NULL REFERENCES jobs ON DELETE CASCADE,
  at timestamptz NOT NULL DEFAULT now(),
  message text NOT NULL
);
CREATE INDEX IF NOT EXISTS events_job ON events (job_id, id);
`

const maxAttempts = 3

var errStale = errors.New("lease lost: another worker owns this job")

type Job struct {
	ID       int64   `json:"id"`
	Customer string  `json:"customer"`
	File     string  `json:"file"`
	Minutes  int     `json:"minutes"`
	Fault    string  `json:"-"`
	State    string  `json:"state"`
	Attempts int     `json:"attempts"`
	Fence    int64   `json:"-"`
	Worker   int     `json:"worker"`
	Error    string  `json:"error"`
	Seconds  float64 `json:"seconds"`

	Created, Finished float64 `json:"-"`
}

const jobCols = `id, customer, file, minutes, fault, state, attempts, fence, worker, error,
  COALESCE(extract(epoch FROM finished_at - created_at), 0)::float8,
  extract(epoch FROM created_at)::float8, COALESCE(extract(epoch FROM finished_at), 0)::float8`

func scanJob(r pgx.Row) (Job, error) {
	var j Job
	err := r.Scan(&j.ID, &j.Customer, &j.File, &j.Minutes, &j.Fault, &j.State, &j.Attempts, &j.Fence, &j.Worker, &j.Error, &j.Seconds, &j.Created, &j.Finished)
	return j, err
}

type Store struct{ db *pgxpool.Pool }

func OpenStore(ctx context.Context, url string) (*Store, error) {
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

func (s *Store) Reset(ctx context.Context) error {
	_, err := s.db.Exec(ctx, `TRUNCATE jobs, segments, events RESTART IDENTITY`)
	return err
}

func (s *Store) event(ctx context.Context, id int64, format string, args ...any) error {
	_, err := s.db.Exec(ctx, `INSERT INTO events (job_id, message) VALUES ($1, $2)`, id, fmt.Sprintf(format, args...))
	return err
}

// Submit is idempotent on key: a repeat returns the first job and created=false.
func (s *Store) Submit(ctx context.Context, key, customer, file string, minutes int, fault string) (Job, bool, error) {
	j, err := scanJob(s.db.QueryRow(ctx, `INSERT INTO jobs (idem_key, customer, file, minutes, fault)
		VALUES ($1,$2,$3,$4,$5) ON CONFLICT (idem_key) DO NOTHING RETURNING `+jobCols, key, customer, file, minutes, fault))
	if errors.Is(err, pgx.ErrNoRows) {
		j, err = scanJob(s.db.QueryRow(ctx, `SELECT `+jobCols+` FROM jobs WHERE idem_key = $1`, key))
		if err != nil {
			return Job{}, false, err
		}
		return j, false, s.event(ctx, j.ID, "Same upload sent again: kept the first job, nothing queued twice")
	}
	if err != nil {
		return Job{}, false, err
	}
	return j, true, s.event(ctx, j.ID, "Accepted and queued")
}

// Claim takes the oldest ready job, including one whose worker stopped renewing its lease.
func (s *Store) Claim(ctx context.Context, worker int, lease time.Duration) (Job, bool, error) {
	j, err := scanJob(s.db.QueryRow(ctx, `UPDATE jobs SET state = 'running', attempts = attempts + 1, fence = fence + 1,
		worker = $1, lease_until = now() + $2::interval
		WHERE id = (SELECT id FROM jobs
		  WHERE (state = 'queued' AND run_after <= now()) OR (state = 'running' AND lease_until < now())
		  ORDER BY id FOR UPDATE SKIP LOCKED LIMIT 1)
		RETURNING `+jobCols, worker, interval(lease)))
	if errors.Is(err, pgx.ErrNoRows) {
		return Job{}, false, nil
	}
	if err != nil {
		return Job{}, false, err
	}
	return j, true, s.event(ctx, j.ID, "Worker %d started attempt %d", worker, j.Attempts)
}

func interval(d time.Duration) string { return fmt.Sprintf("%d milliseconds", d.Milliseconds()) }

func (s *Store) Renew(ctx context.Context, j Job, lease time.Duration) error {
	tag, err := s.db.Exec(ctx, `UPDATE jobs SET lease_until = now() + $3::interval
		WHERE id = $1 AND fence = $2 AND state = 'running'`, j.ID, j.Fence, interval(lease))
	if err == nil && tag.RowsAffected() == 0 {
		return errStale
	}
	return err
}

// Complete stores the transcript and closes the job in one transaction, only for the current lease holder.
func (s *Store) Complete(ctx context.Context, j Job, segs []Segment) error {
	tx, err := s.db.Begin(ctx)
	if err != nil {
		return err
	}
	defer tx.Rollback(ctx)
	tag, err := tx.Exec(ctx, `UPDATE jobs SET state = 'done', error = '', finished_at = now(), lease_until = NULL
		WHERE id = $1 AND fence = $2 AND state = 'running'`, j.ID, j.Fence)
	if err != nil {
		return err
	}
	if tag.RowsAffected() == 0 {
		return errStale
	}
	if err := writeBatched(ctx, tx, "segments", j.ID, segs); err != nil {
		return err
	}
	if _, err := tx.Exec(ctx, `INSERT INTO events (job_id, message) VALUES ($1, $2)`, j.ID,
		fmt.Sprintf("Transcript saved (%d passages)", len(segs))); err != nil {
		return err
	}
	return tx.Commit(ctx)
}

// Fail requeues with exponential backoff, or parks the job for a person after maxAttempts.
func (s *Store) Fail(ctx context.Context, j Job, cause error, backoff time.Duration) error {
	state, delay := "queued", backoff<<(j.Attempts-1)
	if j.Attempts >= maxAttempts {
		state, delay = "dead", 0
	}
	tag, err := s.db.Exec(ctx, `UPDATE jobs SET state = $3, error = $4, run_after = now() + $5::interval, lease_until = NULL
		WHERE id = $1 AND fence = $2 AND state = 'running'`, j.ID, j.Fence, state, cause.Error(), interval(delay))
	if err != nil {
		return err
	}
	if tag.RowsAffected() == 0 {
		return errStale
	}
	if state == "dead" {
		return s.event(ctx, j.ID, "Failed %d times (%s): parked for a person", j.Attempts, cause)
	}
	return s.event(ctx, j.ID, "Attempt %d failed (%s): retrying after %s", j.Attempts, cause, delay)
}

// Requeue gives a parked job a repaired file and a fresh set of attempts.
func (s *Store) Requeue(ctx context.Context, id int64) error {
	tag, err := s.db.Exec(ctx, `UPDATE jobs SET state = 'queued', attempts = 0, fault = '', error = '', run_after = now()
		WHERE id = $1 AND state = 'dead'`, id)
	if err != nil {
		return err
	}
	if tag.RowsAffected() == 0 {
		return errors.New("only a parked job can be requeued")
	}
	return s.event(ctx, id, "File replaced by a person and requeued")
}

func (s *Store) Jobs(ctx context.Context) ([]Job, error) {
	rows, err := s.db.Query(ctx, `SELECT `+jobCols+` FROM jobs ORDER BY id LIMIT 500`)
	if err != nil {
		return nil, err
	}
	return pgx.CollectRows(rows, func(r pgx.CollectableRow) (Job, error) { return scanJob(r) })
}

type Event struct {
	At      time.Time `json:"at"`
	Message string    `json:"message"`
}

func (s *Store) Detail(ctx context.Context, id int64) (Job, []Event, []Segment, error) {
	j, err := scanJob(s.db.QueryRow(ctx, `SELECT `+jobCols+` FROM jobs WHERE id = $1`, id))
	if err != nil {
		return Job{}, nil, nil, err
	}
	rows, err := s.db.Query(ctx, `SELECT at, message FROM events WHERE job_id = $1 ORDER BY id`, id)
	if err != nil {
		return j, nil, nil, err
	}
	events, err := pgx.CollectRows(rows, pgx.RowToStructByPos[Event])
	if err != nil {
		return j, nil, nil, err
	}
	rows, err = s.db.Query(ctx, `SELECT seq, start_sec, body FROM segments WHERE job_id = $1 ORDER BY seq`, id)
	if err != nil {
		return j, events, nil, err
	}
	segs, err := pgx.CollectRows(rows, pgx.RowToStructByPos[Segment])
	return j, events, segs, err
}

// Backlog is the unfinished media minutes, which is what the autoscaler sizes the fleet on.
func (s *Store) Backlog(ctx context.Context) (minutes, open int, err error) {
	err = s.db.QueryRow(ctx, `SELECT COALESCE(sum(minutes),0)::int, count(*)::int FROM jobs WHERE state IN ('queued','running')`).Scan(&minutes, &open)
	return
}
