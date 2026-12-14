package client

import (
	"errors"
	"net/http/httptest"
	"testing"

	"orderbook/internal/api"
	"orderbook/internal/engine"
)

func TestRoundTrip(t *testing.T) {
	srv := httptest.NewServer(api.New().Handler())
	defer srv.Close()
	c := New(srv.URL)
	if err := c.Place("alice", engine.Sell, 97, 5); err != nil {
		t.Fatal(err)
	}
	b, err := c.ProduceBlock()
	if err != nil || b.Volume == 0 {
		t.Fatalf("block %+v err %v", b, err)
	}
	got, err := c.Block(b.Height)
	if err != nil || got.Hash != b.Hash {
		t.Fatalf("block lookup %+v err %v", got, err)
	}
	if _, err := c.Book(); err != nil {
		t.Fatal(err)
	}
}

func TestSurfacesAPIErrors(t *testing.T) {
	srv := httptest.NewServer(api.New().Handler())
	defer srv.Close()
	err := New(srv.URL).Place("", engine.Buy, 1, 1)
	var ae *APIError
	if !errors.As(err, &ae) || ae.Status != 400 {
		t.Fatalf("err %v", err)
	}
}
