package testkit

import (
	"context"
	"testing"

	"github.com/jackc/pgx/v5"
)

func drop(t testing.TB, schema string) {
	ctx := context.Background()
	c, err := pgx.Connect(ctx, DatabaseURL)
	if err != nil {
		t.Log(err)
		return
	}
	defer c.Close(ctx)
	if _, err := c.Exec(ctx, "DROP SCHEMA IF EXISTS "+pgx.Identifier{schema}.Sanitize()+" CASCADE"); err != nil {
		t.Log(err)
	}
}
