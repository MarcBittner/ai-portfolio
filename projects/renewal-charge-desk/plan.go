package main

import (
	"context"
	"encoding/json"
	"strings"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
)

type plan struct {
	Millis float64  `json:"millis"`
	Pages  int      `json:"pages"`
	Lines  []string `json:"lines"`
}

type comparison struct {
	Rows    int    `json:"rows"`
	Query   string `json:"query"`
	Without plan   `json:"without"`
	With    plan   `json:"with"`
}

func explain(ctx context.Context, tx pgx.Tx) (plan, error) {
	var p plan
	var raw []byte
	if err := tx.QueryRow(ctx, "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) "+dueQuery).Scan(&raw); err != nil {
		return p, err
	}
	var doc []struct {
		Execution float64 `json:"Execution Time"`
		Plan      struct {
			Hit  int `json:"Shared Hit Blocks"`
			Read int `json:"Shared Read Blocks"`
		} `json:"Plan"`
	}
	if err := json.Unmarshal(raw, &doc); err != nil {
		return p, err
	}
	p.Millis = doc[0].Execution
	p.Pages = doc[0].Plan.Hit + doc[0].Plan.Read
	rows, err := tx.Query(ctx, "EXPLAIN (ANALYZE, COSTS OFF, TIMING OFF, SUMMARY OFF) "+dueQuery)
	if err != nil {
		return p, err
	}
	lines, err := pgx.CollectRows(rows, pgx.RowTo[string])
	p.Lines = lines
	return p, err
}

// compare measures the due-renewals query with its index and, inside a
// transaction that is always rolled back, without it.
func compare(ctx context.Context, db *pgxpool.Pool) (comparison, error) {
	c := comparison{Rows: subscriptionCount, Query: strings.TrimSpace(dueQuery)}
	for _, drop := range []bool{false, true} {
		tx, err := db.Begin(ctx)
		if err != nil {
			return c, err
		}
		var p plan
		if drop {
			_, err = tx.Exec(ctx, "DROP INDEX subscriptions_due")
		}
		if err == nil {
			p, err = explain(ctx, tx)
		}
		tx.Rollback(ctx)
		if err != nil {
			return c, err
		}
		if drop {
			c.Without = p
		} else {
			c.With = p
		}
	}
	return c, nil
}
