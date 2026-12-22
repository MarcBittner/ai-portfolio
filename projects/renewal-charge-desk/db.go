package main

import (
	"context"
	_ "embed"

	"github.com/jackc/pgx/v5/pgxpool"
)

//go:embed schema.sql
var schema string

const subscriptionCount = 200_000

const seed = `
INSERT INTO communities VALUES
  (1, 'Sourdough School', 2900), (2, 'Trail Running Lab', 1900), (3, 'Home Studio Mixing', 4900)
ON CONFLICT DO NOTHING`

const seedSubscriptions = `
INSERT INTO subscriptions
SELECT g, 1 + g % 3,
  CASE WHEN g % 10 = 0 THEN 'cancelled' ELSE 'active' END,
  CASE WHEN g % 400 = 1 THEN now() - make_interval(mins => g % 1000)
       ELSE now() + make_interval(mins => 60 + g % 43000) END
FROM generate_series(1, $1) g
ON CONFLICT DO NOTHING`

func setup(ctx context.Context, db *pgxpool.Pool) error {
	if _, err := db.Exec(ctx, schema); err != nil {
		return err
	}
	if _, err := db.Exec(ctx, seed); err != nil {
		return err
	}
	if _, err := db.Exec(ctx, seedSubscriptions, subscriptionCount); err != nil {
		return err
	}
	_, err := db.Exec(ctx, "ANALYZE subscriptions")
	return err
}
