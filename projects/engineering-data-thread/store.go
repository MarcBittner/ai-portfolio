package main

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"fmt"
	"strings"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
)

const schema = `
CREATE TABLE IF NOT EXISTS artifacts (
  key text PRIMARY KEY, kind text NOT NULL, title text NOT NULL, owner text NOT NULL,
  level int NOT NULL CHECK (level BETWEEN 0 AND 2), unit text NOT NULL, op text NOT NULL DEFAULT '',
  proves text REFERENCES artifacts(key), pos int NOT NULL);
CREATE TABLE IF NOT EXISTS versions (
  id serial PRIMARY KEY, key text NOT NULL REFERENCES artifacts(key), n int NOT NULL,
  value double precision NOT NULL, note text NOT NULL, uri text NOT NULL, hash text NOT NULL UNIQUE,
  UNIQUE (key, n));
CREATE TABLE IF NOT EXISTS links (
  version_id int NOT NULL REFERENCES versions(id), input_id int NOT NULL REFERENCES versions(id),
  PRIMARY KEY (version_id, input_id));
CREATE TABLE IF NOT EXISTS audit (
  seq int PRIMARY KEY, at text NOT NULL, actor text NOT NULL, action text NOT NULL, hash text NOT NULL);
`

const maxVersions = 200

var errRefused = errors.New("refused")

func refuse(format string, args ...any) error {
	return fmt.Errorf("%w: "+format, append([]any{errRefused}, args...)...)
}

type Store struct{ db *pgxpool.Pool }

func Open(ctx context.Context, url string) (*Store, error) {
	db, err := pgxpool.New(ctx, url)
	if err != nil {
		return nil, err
	}
	if _, err := db.Exec(ctx, schema); err != nil {
		return nil, err
	}
	s := &Store{db}
	var n int
	if err := db.QueryRow(ctx, "SELECT count(*) FROM artifacts").Scan(&n); err != nil {
		return nil, err
	}
	if n == 0 {
		return s, s.Reset(ctx)
	}
	return s, nil
}

// write runs fn in a transaction that holds the single writer lock, so versions and the audit chain cannot fork.
func (s *Store) write(ctx context.Context, fn func(pgx.Tx) error) error {
	return pgx.BeginFunc(ctx, s.db, func(tx pgx.Tx) error {
		if _, err := tx.Exec(ctx, "SELECT pg_advisory_xact_lock(1)"); err != nil {
			return err
		}
		return fn(tx)
	})
}

type querier interface {
	Query(context.Context, string, ...any) (pgx.Rows, error)
}

func load(ctx context.Context, q querier) (*Graph, error) {
	g := &Graph{Items: map[string]*Artifact{}, ByRef: map[string]*Version{}}
	rows, err := q.Query(ctx, "SELECT key, kind, title, owner, level, unit, op, coalesce(proves,'') FROM artifacts ORDER BY pos")
	if err != nil {
		return nil, err
	}
	items, err := pgx.CollectRows(rows, func(r pgx.CollectableRow) (*Artifact, error) {
		a := &Artifact{}
		return a, r.Scan(&a.Key, &a.Kind, &a.Title, &a.Owner, &a.Level, &a.Unit, &a.Op, &a.Proves)
	})
	if err != nil {
		return nil, err
	}
	for _, a := range items {
		g.Items[a.Key] = a
		g.Order = append(g.Order, a.Key)
	}
	rows, err = q.Query(ctx, `SELECT v.id, v.key, v.n, v.value, v.note, v.uri, v.hash,
		coalesce(array_agg(i.key || ' v' || i.n ORDER BY i.key) FILTER (WHERE i.id IS NOT NULL), '{}')
		FROM versions v LEFT JOIN links l ON l.version_id = v.id LEFT JOIN versions i ON i.id = l.input_id
		GROUP BY v.id ORDER BY v.key, v.n`)
	if err != nil {
		return nil, err
	}
	versions, err := pgx.CollectRows(rows, func(r pgx.CollectableRow) (*Version, error) {
		v := &Version{}
		return v, r.Scan(&v.ID, &v.Key, &v.N, &v.Value, &v.Note, &v.URI, &v.Hash, &v.Inputs)
	})
	if err != nil {
		return nil, err
	}
	for _, v := range versions {
		a := g.Items[v.Key]
		a.All = append(a.All, v)
		a.Latest = v
		g.ByRef[ref(v.Key, v.N)] = v
	}
	return g, nil
}

func (s *Store) Graph(ctx context.Context) (*Graph, error) { return load(ctx, s.db) }

// Lineage walks every upstream version with one recursive query.
func (s *Store) Lineage(ctx context.Context, versionID int) ([]string, error) {
	rows, err := s.db.Query(ctx, `WITH RECURSIVE up(id, depth) AS (
		SELECT $1::int, 0
		UNION
		SELECT l.input_id, up.depth + 1 FROM up JOIN links l ON l.version_id = up.id
	) SELECT v.key || ' v' || v.n FROM up JOIN versions v ON v.id = up.id GROUP BY v.key, v.n ORDER BY min(up.depth), v.key`, versionID)
	if err != nil {
		return nil, err
	}
	return pgx.CollectRows(rows, pgx.RowTo[string])
}

func addVersion(ctx context.Context, tx pgx.Tx, v *Version, inputs []*Version) error {
	hashes := []string{}
	for _, in := range inputs {
		hashes = append(hashes, in.Hash)
	}
	v.Hash = versionHash(v, hashes)
	err := tx.QueryRow(ctx, "INSERT INTO versions (key,n,value,note,uri,hash) VALUES ($1,$2,$3,$4,$5,$6) RETURNING id",
		v.Key, v.N, v.Value, v.Note, v.URI, v.Hash).Scan(&v.ID)
	if err != nil {
		return err
	}
	for _, in := range inputs {
		if _, err := tx.Exec(ctx, "INSERT INTO links VALUES ($1,$2)", v.ID, in.ID); err != nil {
			return err
		}
	}
	return nil
}

func uri(key string, n int) string { return fmt.Sprintf("s3://customer-vault/%s/v%d", key, n) }

// Publish registers the next version, built on the current version of whatever the previous one used.
func (s *Store) Publish(ctx context.Context, actor string, clearance int, key string, value float64, note string) (*Version, error) {
	var out *Version
	err := s.write(ctx, func(tx pgx.Tx) error {
		g, err := load(ctx, tx)
		if err != nil {
			return err
		}
		a := g.Items[key]
		if a == nil || a.Level > clearance {
			return refuse("%s is not an item you can change", key)
		}
		if len(g.ByRef) >= maxVersions {
			return refuse("the demo is full, press Reset sample data")
		}
		inputs := []*Version{}
		for _, r := range a.Latest.Inputs {
			inputs = append(inputs, g.Items[g.ByRef[r].Key].Latest)
		}
		n := a.Latest.N + 1
		out = &Version{Key: key, N: n, Value: value, Note: note, URI: uri(key, n)}
		if err := addVersion(ctx, tx, out, inputs); err != nil {
			return err
		}
		for _, in := range inputs {
			out.Inputs = append(out.Inputs, ref(in.Key, in.N))
		}
		return appendAudit(ctx, tx, actor, fmt.Sprintf("published %s = %g %s", ref(key, n), value, a.Unit))
	})
	return out, err
}

type Entry struct {
	Seq    int    `json:"seq"`
	At     string `json:"at"`
	Actor  string `json:"actor"`
	Action string `json:"action"`
	Hash   string `json:"hash"`
}

func entryHash(prev string, e Entry) string {
	sum := sha256.Sum256([]byte(strings.Join([]string{prev, fmt.Sprint(e.Seq), e.At, e.Actor, e.Action}, "\x1f")))
	return hex.EncodeToString(sum[:])
}

func appendAudit(ctx context.Context, tx pgx.Tx, actor, action string) error {
	var prev string
	e := Entry{Seq: 1, At: time.Now().UTC().Format(time.RFC3339), Actor: actor, Action: action}
	err := tx.QueryRow(ctx, "SELECT seq+1, hash FROM audit ORDER BY seq DESC LIMIT 1").Scan(&e.Seq, &prev)
	if err != nil && !errors.Is(err, pgx.ErrNoRows) {
		return err
	}
	_, err = tx.Exec(ctx, "INSERT INTO audit VALUES ($1,$2,$3,$4,$5)", e.Seq, e.At, e.Actor, e.Action, entryHash(prev, e))
	return err
}

func (s *Store) Record(ctx context.Context, actor, action string) error {
	return s.write(ctx, func(tx pgx.Tx) error {
		// Claim checks are unauthenticated here, so the log is bounded.
		var n int
		if err := tx.QueryRow(ctx, "SELECT count(*) FROM audit").Scan(&n); err != nil {
			return err
		}
		if n >= 500 {
			return refuse("the audit log is full, press Reset sample data")
		}
		return appendAudit(ctx, tx, actor, action)
	})
}

func (s *Store) Audit(ctx context.Context) ([]Entry, error) {
	rows, err := s.db.Query(ctx, "SELECT seq, at, actor, action, hash FROM audit ORDER BY seq")
	if err != nil {
		return nil, err
	}
	return pgx.CollectRows(rows, pgx.RowToStructByPos[Entry])
}

func brokenAt(entries []Entry) int {
	prev := ""
	for i, e := range entries {
		if e.Seq != i+1 || e.Hash != entryHash(prev, e) {
			return e.Seq
		}
		prev = e.Hash
	}
	return 0
}

type seedItem struct {
	a      Artifact
	value  float64
	note   string
	inputs []string
}

var seed = []seedItem{
	{Artifact{Key: "REQ-1", Kind: "requirement", Title: "Wing tip deflection under gust load", Owner: "Airframe prime", Level: Controlled, Unit: "mm", Op: "<="}, 12, "Baseline requirement", nil},
	{Artifact{Key: "REQ-2", Kind: "requirement", Title: "Spar mass", Owner: "Airframe prime", Level: Public, Unit: "kg", Op: "<="}, 4.5, "Baseline requirement", nil},
	{Artifact{Key: "REQ-3", Kind: "requirement", Title: "First bending frequency", Owner: "Airframe prime", Level: Controlled, Unit: "Hz", Op: ">="}, 18, "Added after design review", nil},
	{Artifact{Key: "REQ-4", Kind: "requirement", Title: "Fatigue life at mission load", Owner: "Program office", Level: Restricted, Unit: "cycles", Op: ">="}, 20000, "Baseline requirement", nil},
	{Artifact{Key: "MOD-1", Kind: "model", Title: "Wing spar CAD model, wall thickness", Owner: "Structures supplier", Level: Controlled, Unit: "mm"}, 3.6, "Release for analysis", nil},
	{Artifact{Key: "SIM-1", Kind: "simulation", Title: "Gust load simulation, tip deflection", Owner: "Analysis partner", Level: Controlled, Unit: "mm", Proves: "REQ-1"}, 10.4, "Nominal gust case", []string{"MOD-1", "REQ-1"}},
	{Artifact{Key: "TEST-2", Kind: "test", Title: "Spar weigh test", Owner: "Structures supplier", Level: Public, Unit: "kg", Proves: "REQ-2"}, 4.2, "First article", []string{"MOD-1", "REQ-2"}},
	{Artifact{Key: "TEST-4", Kind: "test", Title: "Spar fatigue rig test", Owner: "Program office", Level: Restricted, Unit: "cycles", Proves: "REQ-4"}, 26000, "Rig run complete", []string{"MOD-1", "REQ-4"}},
}

func (s *Store) Reset(ctx context.Context) error {
	return s.write(ctx, func(tx pgx.Tx) error {
		if _, err := tx.Exec(ctx, "TRUNCATE links, versions, artifacts, audit RESTART IDENTITY"); err != nil {
			return err
		}
		added := map[string]*Version{}
		for i, it := range seed {
			a := it.a
			if _, err := tx.Exec(ctx, "INSERT INTO artifacts VALUES ($1,$2,$3,$4,$5,$6,$7,nullif($8,''),$9)",
				a.Key, a.Kind, a.Title, a.Owner, a.Level, a.Unit, a.Op, a.Proves, i); err != nil {
				return err
			}
			inputs := []*Version{}
			for _, k := range it.inputs {
				inputs = append(inputs, added[k])
			}
			v := &Version{Key: a.Key, N: 1, Value: it.value, Note: it.note, URI: uri(a.Key, 1)}
			if err := addVersion(ctx, tx, v, inputs); err != nil {
				return err
			}
			added[a.Key] = v
		}
		return appendAudit(ctx, tx, "system", "loaded sample data")
	})
}
