package main

import (
	"context"
	"encoding/json"
	"errors"
	"slices"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
)

const schema = `
CREATE TABLE IF NOT EXISTS cases (n serial, trust text, field text, expected text NOT NULL, why text NOT NULL, source text NOT NULL, PRIMARY KEY (trust, field));
CREATE TABLE IF NOT EXISTS shipped (one bool PRIMARY KEY DEFAULT true, pipeline text NOT NULL, extraction jsonb NOT NULL);
CREATE TABLE IF NOT EXISTS runs (pipeline text PRIMARY KEY, base text NOT NULL, suite int NOT NULL, extraction jsonb NOT NULL);
`

type Store struct{ db *pgxpool.Pool }

type Run struct {
	Base       string
	Suite      int
	Extraction Extraction
}

func open(ctx context.Context, url string) (*Store, error) {
	db, err := pgxpool.New(ctx, url)
	if err != nil {
		return nil, err
	}
	if _, err := db.Exec(ctx, schema); err != nil {
		return nil, err
	}
	s := &Store{db}
	var n int
	if err := db.QueryRow(ctx, `SELECT count(*) FROM shipped`).Scan(&n); err != nil {
		return nil, err
	}
	if n == 0 {
		return s, s.Reset(ctx)
	}
	return s, nil
}

func (s *Store) Reset(ctx context.Context) error {
	first, _ := json.Marshal(extract(ctx, latestMention, nil))
	return pgx.BeginFunc(ctx, s.db, func(tx pgx.Tx) error {
		if _, err := tx.Exec(ctx, `TRUNCATE cases, shipped, runs RESTART IDENTITY`); err != nil {
			return err
		}
		for _, c := range seedCases {
			if _, err := tx.Exec(ctx, `INSERT INTO cases (trust, field, expected, why, source) VALUES ($1,$2,$3,$4,$5)`,
				c.Trust, c.Field, c.Expected, c.Why, c.Source); err != nil {
				return err
			}
		}
		_, err := tx.Exec(ctx, `INSERT INTO shipped (pipeline, extraction) VALUES ($1,$2)`, latestMention, first)
		return err
	})
}

func (s *Store) Cases(ctx context.Context) ([]Case, error) {
	rows, err := s.db.Query(ctx, `SELECT trust, field, expected, why, source FROM cases ORDER BY n`)
	if err != nil {
		return nil, err
	}
	return pgx.CollectRows(rows, pgx.RowToStructByPos[Case])
}

func (s *Store) Shipped(ctx context.Context) (pipeline string, x Extraction, err error) {
	var raw []byte
	if err = s.db.QueryRow(ctx, `SELECT pipeline, extraction FROM shipped`).Scan(&pipeline, &raw); err == nil {
		err = json.Unmarshal(raw, &x)
	}
	return
}

func (s *Store) SaveRun(ctx context.Context, pipeline string, r Run) error {
	raw, _ := json.Marshal(r.Extraction)
	_, err := s.db.Exec(ctx, `INSERT INTO runs VALUES ($1,$2,$3,$4)
		ON CONFLICT (pipeline) DO UPDATE SET base = $2, suite = $3, extraction = $4`, pipeline, r.Base, r.Suite, raw)
	return err
}

// Ship promotes the stored run, re-scored against the suite as it is now.
func (s *Store) Ship(ctx context.Context, pipeline string) error {
	cases, err := s.Cases(ctx)
	if err != nil {
		return err
	}
	base, current, err := s.Shipped(ctx)
	if err != nil {
		return err
	}
	var r Run
	var raw []byte
	err = s.db.QueryRow(ctx, `SELECT base, suite, extraction FROM runs WHERE pipeline = $1`, pipeline).Scan(&r.Base, &r.Suite, &raw)
	if errors.Is(err, pgx.ErrNoRows) {
		return refuse(409, "Run the suite on this version first.")
	}
	if err != nil {
		return err
	}
	if err := json.Unmarshal(raw, &r.Extraction); err != nil {
		return err
	}
	if r.Base != base || r.Suite != len(cases) {
		return refuse(409, "The suite or the shipped version changed since that run. Run it again.")
	}
	if rep := score(cases, current.Answers, r.Extraction.Answers); !rep.Pass {
		return refuse(409, "Blocked: this version gets a case wrong that the shipped version does not.")
	}
	_, err = s.db.Exec(ctx, `UPDATE shipped SET pipeline = $1, extraction = $2`, pipeline, raw)
	return err
}

// Verify turns a reviewer's correction into an eval case.
func (s *Store) Verify(ctx context.Context, trust, field, value, para string) error {
	_, err := checkCorrection(trust, field, value, para)
	if err != nil {
		return err
	}
	cases, err := s.Cases(ctx)
	if err != nil {
		return err
	}
	i := slices.IndexFunc(cases, func(c Case) bool { return c.Trust == trust && c.Field == field })
	if i >= 0 && cases[i].Expected != value {
		return refuse(409, "The suite already has a verified answer that differs: "+cases[i].Expected+".")
	}
	source := ""
	for _, d := range findTrust(trust).Docs {
		if slices.ContainsFunc(d.Paras, func(p Para) bool { return p.ID == para }) {
			source = d.Title
		}
	}
	_, err = s.db.Exec(ctx, `INSERT INTO cases (trust, field, expected, why, source) VALUES ($1,$2,$3,$4,'reviewer')
		ON CONFLICT (trust, field) DO UPDATE SET source = 'reviewer'`,
		trust, field, value, "Reviewer correction, supported by the "+source)
	return err
}
