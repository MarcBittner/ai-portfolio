package main

import (
	"context"
	"fmt"
	"time"

	"github.com/jackc/pgx/v5"
)

// writeBatched inserts a whole transcript in one round trip; replays change nothing.
func writeBatched(ctx context.Context, tx pgx.Tx, table string, jobID int64, segs []Segment) error {
	seqs, starts, bodies := make([]int32, len(segs)), make([]int32, len(segs)), make([]string, len(segs))
	for i, s := range segs {
		seqs[i], starts[i], bodies[i] = int32(s.Seq), int32(s.Start), s.Text
	}
	_, err := tx.Exec(ctx, `INSERT INTO `+table+` (job_id, seq, start_sec, body)
		SELECT $1, * FROM unnest($2::int[], $3::int[], $4::text[]) ON CONFLICT (job_id, seq) DO NOTHING`,
		jobID, seqs, starts, bodies)
	return err
}

func writeRowByRow(ctx context.Context, tx pgx.Tx, table string, jobID int64, segs []Segment) error {
	for _, s := range segs {
		if _, err := tx.Exec(ctx, `INSERT INTO `+table+` (job_id, seq, start_sec, body) VALUES ($1,$2,$3,$4)
			ON CONFLICT (job_id, seq) DO NOTHING`, jobID, s.Seq, s.Start, s.Text); err != nil {
			return err
		}
	}
	return nil
}

type WriteResult struct {
	Method     string  `json:"method"`
	Passages   int     `json:"passages"`
	Statements int     `json:"statements"`
	Millis     float64 `json:"millis"`
}

// MeasureWrites times both write paths on a scratch table that is dropped with the transaction.
func (s *Store) MeasureWrites(ctx context.Context, passages int) ([]WriteResult, error) {
	segs := make([]Segment, passages)
	for i := range segs {
		segs[i] = Segment{Seq: i, Start: i * 15, Text: fmt.Sprintf("Passage %d of a long recording.", i+1)}
	}
	paths := []struct {
		name       string
		statements int
		write      func(context.Context, pgx.Tx, string, int64, []Segment) error
	}{
		{"One insert per passage", passages, writeRowByRow},
		{"One batched insert", 1, writeBatched},
	}
	var out []WriteResult
	for _, p := range paths {
		tx, err := s.db.Begin(ctx)
		if err != nil {
			return nil, err
		}
		_, err = tx.Exec(ctx, `CREATE TEMP TABLE scratch (job_id bigint, seq int, start_sec int, body text,
			PRIMARY KEY (job_id, seq)) ON COMMIT DROP`)
		var took time.Duration
		if err == nil {
			start := time.Now()
			err = p.write(ctx, tx, "scratch", 1, segs)
			took = time.Since(start)
		}
		_ = tx.Rollback(ctx)
		if err != nil {
			return nil, err
		}
		out = append(out, WriteResult{p.name, passages, p.statements, float64(took.Microseconds()) / 1000})
	}
	return out, nil
}
