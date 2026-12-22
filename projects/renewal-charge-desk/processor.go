package main

import (
	"context"
	"errors"

	"github.com/jackc/pgx/v5/pgxpool"
)

var errTimeout = errors.New("processor timed out")

type charge struct {
	ID       int64
	MemberID int
	Amount   int
}

// processor is a simulated card processor. Like real ones, it returns the
// original charge when an idempotency key is sent again.
type processor struct{ db *pgxpool.Pool }

func (p processor) charge(ctx context.Context, run int64, member, amount int, key string, dropReply bool) (charge, error) {
	c := charge{MemberID: member}
	err := p.db.QueryRow(ctx, `
		INSERT INTO processor_charges (run_id, member_id, amount_cents, idempotency_key)
		VALUES ($1, $2, $3, $4)
		ON CONFLICT (idempotency_key) DO UPDATE SET idempotency_key = EXCLUDED.idempotency_key
		RETURNING id, amount_cents`, run, member, amount, key).Scan(&c.ID, &c.Amount)
	if err != nil {
		return charge{}, err
	}
	if dropReply {
		return charge{}, errTimeout
	}
	return c, nil
}
