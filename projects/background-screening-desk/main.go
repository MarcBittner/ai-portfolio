// Command screeningdesk serves a background screening demo: candidate consent, record review and adverse action.
package main

import (
	"context"
	"log"
	"net/http"
	"os"
	"time"

	"github.com/jackc/pgx/v5/pgxpool"
)

func open(ctx context.Context, url string) (store, error) {
	db, err := pgxpool.New(ctx, url)
	if err != nil {
		return store{}, err
	}
	if _, err := db.Exec(ctx, schema); err != nil {
		return store{}, err
	}
	s := store{db}
	return s, s.reset(ctx)
}

func main() {
	s, err := open(context.Background(), os.Getenv("DATABASE_URL"))
	if err != nil {
		log.Fatal(err)
	}
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	srv := &http.Server{Addr: ":" + port, Handler: handler(s, gatewayURL()), ReadHeaderTimeout: 10 * time.Second}
	log.Print("listening on " + port)
	log.Fatal(srv.ListenAndServe())
}
