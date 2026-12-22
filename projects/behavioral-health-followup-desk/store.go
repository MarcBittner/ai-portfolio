package main

import (
	"context"
	"encoding/json"
	"errors"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
)

const schema = `
CREATE TABLE IF NOT EXISTS notes (id int PRIMARY KEY, title text NOT NULL, patient jsonb NOT NULL, body text NOT NULL, next_visit text NOT NULL);
CREATE TABLE IF NOT EXISTS runs (note_id int PRIMARY KEY REFERENCES notes ON DELETE CASCADE, result jsonb NOT NULL, approved_by text, final_text text);
CREATE TABLE IF NOT EXISTS releases (version serial PRIMARY KEY, config jsonb NOT NULL, proposal text NOT NULL, approved_by text NOT NULL);
CREATE TABLE IF NOT EXISTS spend (day date PRIMARY KEY, usd numeric NOT NULL);
CREATE TABLE IF NOT EXISTS budget (one bool PRIMARY KEY DEFAULT true, cap numeric NOT NULL);
CREATE TABLE IF NOT EXISTS audit (id serial PRIMARY KEY, at timestamptz NOT NULL DEFAULT now(), actor text NOT NULL, action text NOT NULL, note_id int);
`

const defaultCap = 0.05

type Store struct{ db *pgxpool.Pool }

type Run struct {
	Result
	ApprovedBy string `json:"approvedBy,omitempty"`
	FinalText  string `json:"finalText,omitempty"`
}

type AuditRow struct {
	Actor  string `json:"actor"`
	Action string `json:"action"`
	NoteID *int   `json:"noteId"`
}

var errConflict = errors.New("that message is not waiting for approval")

func open(ctx context.Context, url string) (*Store, error) {
	db, err := pgxpool.New(ctx, url)
	if err != nil {
		return nil, err
	}
	if _, err := db.Exec(ctx, schema); err != nil {
		return nil, err
	}
	return &Store{db}, nil
}

func (s *Store) Reset(ctx context.Context) error {
	if _, err := s.db.Exec(ctx, `TRUNCATE runs, notes, releases, spend, budget, audit RESTART IDENTITY`); err != nil {
		return err
	}
	if err := s.SetCap(ctx, defaultCap); err != nil {
		return err
	}
	for _, n := range seedNotes {
		p, _ := json.Marshal(n.Patient)
		if _, err := s.db.Exec(ctx, `INSERT INTO notes VALUES ($1,$2,$3,$4,$5)`, n.ID, n.Title, p, n.Body, n.NextVisit); err != nil {
			return err
		}
		if err := s.SaveRun(ctx, n.ID, runAgent(ctx, n, baseConfig(), Options{})); err != nil {
			return err
		}
	}
	return nil
}

func (s *Store) Notes(ctx context.Context) ([]Note, error) {
	rows, err := s.db.Query(ctx, `SELECT id, title, patient, body, next_visit FROM notes ORDER BY id`)
	if err != nil {
		return nil, err
	}
	return pgx.CollectRows(rows, func(r pgx.CollectableRow) (n Note, err error) {
		err = r.Scan(&n.ID, &n.Title, &n.Patient, &n.Body, &n.NextVisit)
		return
	})
}

func (s *Store) Note(ctx context.Context, id int) (n Note, err error) {
	err = s.db.QueryRow(ctx, `SELECT id, title, patient, body, next_visit FROM notes WHERE id=$1`, id).
		Scan(&n.ID, &n.Title, &n.Patient, &n.Body, &n.NextVisit)
	return
}

func (s *Store) SetBody(ctx context.Context, id int, body string) error {
	_, err := s.db.Exec(ctx, `UPDATE notes SET body=$2 WHERE id=$1`, id, body)
	return err
}

func (s *Store) SaveRun(ctx context.Context, id int, r Result) error {
	b, err := json.Marshal(r)
	if err != nil {
		return err
	}
	_, err = s.db.Exec(ctx, `INSERT INTO runs (note_id, result) VALUES ($1,$2)
		ON CONFLICT (note_id) DO UPDATE SET result=$2, approved_by=NULL, final_text=NULL`, id, b)
	return err
}

func (s *Store) Runs(ctx context.Context) (map[int]Run, error) {
	rows, err := s.db.Query(ctx, `SELECT note_id, result, coalesce(approved_by,''), coalesce(final_text,'') FROM runs`)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	out := map[int]Run{}
	for rows.Next() {
		var id int
		var r Run
		if err := rows.Scan(&id, &r.Result, &r.ApprovedBy, &r.FinalText); err != nil {
			return nil, err
		}
		if r.ApprovedBy != "" {
			r.Status = "approved"
		}
		out[id] = r
	}
	return out, rows.Err()
}

// Approve succeeds only once, and only for a run that stopped to wait for a person.
func (s *Store) Approve(ctx context.Context, id int, who, text string) error {
	tag, err := s.db.Exec(ctx, `UPDATE runs SET approved_by=$2, final_text=$3
		WHERE note_id=$1 AND approved_by IS NULL AND result->>'status'='needs approval'`, id, who, text)
	if err == nil && tag.RowsAffected() == 0 {
		return errConflict
	}
	return err
}

func (s *Store) Config(ctx context.Context) (Config, int, error) {
	var c Config
	var v int
	err := s.db.QueryRow(ctx, `SELECT config, version FROM releases ORDER BY version DESC LIMIT 1`).Scan(&c, &v)
	if errors.Is(err, pgx.ErrNoRows) {
		return baseConfig(), 0, nil
	}
	return c, v, err
}

func (s *Store) Release(ctx context.Context, c Config, proposal, who string) error {
	b, _ := json.Marshal(c)
	_, err := s.db.Exec(ctx, `INSERT INTO releases (config, proposal, approved_by) VALUES ($1,$2,$3)`, b, proposal, who)
	return err
}

func (s *Store) Budget(ctx context.Context) (limit, spent float64, err error) {
	err = s.db.QueryRow(ctx, `SELECT coalesce((SELECT cap FROM budget),$1)::float8,
		coalesce((SELECT usd FROM spend WHERE day=current_date),0)::float8`, defaultCap).Scan(&limit, &spent)
	return
}

func (s *Store) SetCap(ctx context.Context, limit float64) error {
	_, err := s.db.Exec(ctx, `INSERT INTO budget (cap) VALUES ($1) ON CONFLICT (one) DO UPDATE SET cap=$1`, limit)
	return err
}

func (s *Store) Spend(ctx context.Context, usd float64) error {
	_, err := s.db.Exec(ctx, `INSERT INTO spend VALUES (current_date,$1) ON CONFLICT (day) DO UPDATE SET usd=spend.usd+$1`, usd)
	return err
}

// Log takes no free text from a note, so the audit trail cannot carry patient information.
func (s *Store) Log(ctx context.Context, actor, action string, noteID int) error {
	var id *int
	if noteID > 0 {
		id = &noteID
	}
	_, err := s.db.Exec(ctx, `INSERT INTO audit (actor, action, note_id) VALUES ($1,$2,$3)`, actor, action, id)
	return err
}

func (s *Store) Audit(ctx context.Context) ([]AuditRow, error) {
	rows, err := s.db.Query(ctx, `SELECT actor, action, note_id FROM audit ORDER BY id DESC LIMIT 12`)
	if err != nil {
		return nil, err
	}
	return pgx.CollectRows(rows, func(r pgx.CollectableRow) (a AuditRow, err error) {
		err = r.Scan(&a.Actor, &a.Action, &a.NoteID)
		return
	})
}
