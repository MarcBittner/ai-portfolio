package promo

import (
	"context"
	"errors"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
)

const schema = `
CREATE TABLE IF NOT EXISTS clusters (
  name text PRIMARY KEY, region text NOT NULL, stage text NOT NULL, wave int NOT NULL,
  desired text NOT NULL, live text NOT NULL, phase text NOT NULL, message text NOT NULL DEFAULT '',
  attempts int NOT NULL DEFAULT 0, changed_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS promotions (
  id bigserial PRIMARY KEY, version text NOT NULL, stage text NOT NULL, status text NOT NULL,
  reason text NOT NULL DEFAULT '', requested_by text NOT NULL, approved_by text NOT NULL DEFAULT '',
  previous text NOT NULL);
CREATE UNIQUE INDEX IF NOT EXISTS one_open_per_stage ON promotions (stage) WHERE status NOT IN ('Complete','RolledBack');
CREATE TABLE IF NOT EXISTS freezes (region text PRIMARY KEY);
CREATE TABLE IF NOT EXISTS audit (
  seq bigserial PRIMARY KEY, at timestamptz NOT NULL, actor text NOT NULL, action text NOT NULL,
  version text NOT NULL, detail text NOT NULL, prev text NOT NULL, hash text NOT NULL);`

const BaseVersion = "v2.3.0"

var Releases = []string{"v2.4.0", "v2.4.1"}

var seedFleet = []struct {
	name, region, stage string
	wave                int
}{
	{"dev-usw2", "us-west-2", "dev", 1},
	{"stg-use1", "us-east-1", "staging", 1},
	{"stg-usw2", "us-west-2", "staging", 1},
	{"prod-apse1-a", "ap-southeast-1", "prod", 1},
	{"prod-apse1-b", "ap-southeast-1", "prod", 1},
	{"prod-use1-a", "us-east-1", "prod", 2},
	{"prod-use1-b", "us-east-1", "prod", 2},
	{"prod-usw2-a", "us-west-2", "prod", 2},
	{"prod-usw2-b", "us-west-2", "prod", 2},
	{"prod-euw1-a", "eu-west-1", "prod", 3},
	{"prod-euw1-b", "eu-west-1", "prod", 3},
	{"prod-euc1-a", "eu-central-1", "prod", 3},
}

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
	s := &Store{db}
	var n int
	if err := db.QueryRow(ctx, "SELECT count(*) FROM clusters").Scan(&n); err != nil {
		return nil, err
	}
	if n == 0 {
		return s, s.Reset(ctx)
	}
	return s, nil
}

func (s *Store) Close() { s.db.Close() }

func (s *Store) Reset(ctx context.Context) error {
	err := pgx.BeginFunc(ctx, s.db, func(tx pgx.Tx) error {
		if _, err := tx.Exec(ctx, "TRUNCATE clusters, promotions, freezes, audit RESTART IDENTITY"); err != nil {
			return err
		}
		for _, c := range seedFleet {
			if _, err := tx.Exec(ctx, "INSERT INTO clusters (name,region,stage,wave,desired,live,phase) VALUES ($1,$2,$3,$4,$5,$5,$6)",
				c.name, c.region, c.stage, c.wave, BaseVersion, PhaseHealthy); err != nil {
				return err
			}
		}
		return nil
	})
	if err != nil {
		return err
	}
	return s.Record(ctx, "system", "fleet.seeded", BaseVersion, "12 clusters in 5 regions")
}

// Record appends to the hash chain; the table lock keeps two writers from sharing a predecessor.
func (s *Store) Record(ctx context.Context, actor, action, version, detail string) error {
	return pgx.BeginFunc(ctx, s.db, func(tx pgx.Tx) error {
		if _, err := tx.Exec(ctx, "LOCK TABLE audit IN EXCLUSIVE MODE"); err != nil {
			return err
		}
		e := Entry{At: time.Now().UTC().Truncate(time.Microsecond), Actor: actor, Action: action, Version: version, Detail: detail}
		err := tx.QueryRow(ctx, "SELECT hash FROM audit ORDER BY seq DESC LIMIT 1").Scan(&e.Prev)
		if err != nil && !errors.Is(err, pgx.ErrNoRows) {
			return err
		}
		_, err = tx.Exec(ctx, "INSERT INTO audit (at,actor,action,version,detail,prev,hash) VALUES ($1,$2,$3,$4,$5,$6,$7)",
			e.At, e.Actor, e.Action, e.Version, e.Detail, e.Prev, e.digest())
		return err
	})
}

func (s *Store) Audit(ctx context.Context) ([]Entry, error) {
	rows, err := s.db.Query(ctx, "SELECT seq,at,actor,action,version,detail,prev,hash FROM audit ORDER BY seq")
	if err != nil {
		return nil, err
	}
	return pgx.CollectRows(rows, pgx.RowToStructByPos[Entry])
}

const clusterCols = "name,region,stage,wave,desired,live,phase,message,attempts"

func (s *Store) Fleet(ctx context.Context) ([]Cluster, error) {
	rows, err := s.db.Query(ctx, "SELECT "+clusterCols+" FROM clusters ORDER BY array_position(ARRAY['dev','staging','prod'], stage), wave, name")
	if err != nil {
		return nil, err
	}
	return pgx.CollectRows(rows, pgx.RowToStructByPos[Cluster])
}

// Cluster returns the row and how long it has been in its current phase.
func (s *Store) Cluster(ctx context.Context, name string) (Cluster, time.Duration, error) {
	var c Cluster
	var secs float64
	err := s.db.QueryRow(ctx, "SELECT "+clusterCols+", extract(epoch FROM now()-changed_at)::float8 FROM clusters WHERE name=$1", name).
		Scan(&c.Name, &c.Region, &c.Stage, &c.Wave, &c.Desired, &c.Live, &c.Phase, &c.Message, &c.Attempts, &secs)
	return c, time.Duration(secs * float64(time.Second)), err
}

func (s *Store) SaveCluster(ctx context.Context, c Cluster) error {
	_, err := s.db.Exec(ctx, "UPDATE clusters SET live=$2, phase=$3, message=$4, attempts=$5, changed_at=now() WHERE name=$1",
		c.Name, c.Live, c.Phase, c.Message, c.Attempts)
	return err
}

func (s *Store) SetDesired(ctx context.Context, name, version string) error {
	_, err := s.db.Exec(ctx, "UPDATE clusters SET desired=$2, phase=$3, message='', attempts=0, changed_at=now() WHERE name=$1",
		name, version, PhaseOutOfSync)
	return err
}

func (s *Store) Promotions(ctx context.Context) ([]Promotion, error) {
	rows, err := s.db.Query(ctx, "SELECT id,version,stage,status,reason,requested_by,approved_by FROM promotions ORDER BY id DESC")
	if err != nil {
		return nil, err
	}
	return pgx.CollectRows(rows, pgx.RowToStructByPos[Promotion])
}

func (s *Store) Promotion(ctx context.Context, id int64) (Promotion, string, error) {
	var p Promotion
	var previous string
	err := s.db.QueryRow(ctx, "SELECT id,version,stage,status,reason,requested_by,approved_by,previous FROM promotions WHERE id=$1", id).
		Scan(&p.ID, &p.Version, &p.Stage, &p.Status, &p.Reason, &p.RequestedBy, &p.ApprovedBy, &previous)
	if errors.Is(err, pgx.ErrNoRows) {
		return p, "", refuse("no promotion %d", id)
	}
	return p, previous, err
}

func (s *Store) CreatePromotion(ctx context.Context, p Promotion, previous string) (int64, error) {
	var id int64
	err := s.db.QueryRow(ctx, "INSERT INTO promotions (version,stage,status,reason,requested_by,previous) VALUES ($1,$2,$3,$4,$5,$6) RETURNING id",
		p.Version, p.Stage, p.Status, p.Reason, p.RequestedBy, previous).Scan(&id)
	return id, err
}

func (s *Store) SavePromotion(ctx context.Context, p Promotion) error {
	_, err := s.db.Exec(ctx, "UPDATE promotions SET status=$2, reason=$3, approved_by=$4 WHERE id=$1", p.ID, p.Status, p.Reason, p.ApprovedBy)
	return err
}

func (s *Store) Frozen(ctx context.Context) (map[string]bool, error) {
	rows, err := s.db.Query(ctx, "SELECT region FROM freezes")
	if err != nil {
		return nil, err
	}
	regions, err := pgx.CollectRows(rows, pgx.RowTo[string])
	m := map[string]bool{}
	for _, r := range regions {
		m[r] = true
	}
	return m, err
}

func (s *Store) SetFreeze(ctx context.Context, region string, on bool) error {
	q := "DELETE FROM freezes WHERE region=$1"
	if on {
		q = "INSERT INTO freezes VALUES ($1) ON CONFLICT DO NOTHING"
	}
	_, err := s.db.Exec(ctx, q, region)
	return err
}
