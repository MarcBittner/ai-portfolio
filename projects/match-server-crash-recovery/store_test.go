package main

import (
	"context"
	"os"
	"os/exec"
	"path/filepath"
	"sync"
	"testing"
	"time"
)

var testRedisURL string

// TestMain lets the test binary stand in for the match server program, and starts
// a private Redis when none is given.
func TestMain(m *testing.M) {
	if len(os.Args) > 1 && os.Args[1] == "gameserver" {
		runGameServer(os.Args[2:])
		return
	}
	testRedisURL = os.Getenv("REDIS_URL")
	var cmd *exec.Cmd
	var dir string
	if testRedisURL == "" {
		dir, _ = os.MkdirTemp("", "rd")
		sock := filepath.Join(dir, "r.sock")
		cmd = exec.Command("redis-server", "--port", "0", "--unixsocket", sock, "--save", "", "--dir", dir)
		if err := cmd.Start(); err != nil {
			panic(err)
		}
		testRedisURL = "unix://" + sock
		for i := 0; i < 100; i++ {
			if _, err := os.Stat(sock); err == nil {
				break
			}
			time.Sleep(20 * time.Millisecond)
		}
	}
	code := m.Run()
	if cmd != nil {
		_ = cmd.Process.Kill()
		_ = cmd.Wait()
		_ = os.RemoveAll(dir)
	}
	os.Exit(code)
}

func testStore(t *testing.T) (*Store, string) {
	t.Helper()
	s, err := OpenStore(testRedisURL)
	if err != nil {
		t.Fatal(err)
	}
	room := "test-" + t.Name()
	_ = s.Delete(context.Background(), room)
	t.Cleanup(func() { _ = s.Delete(context.Background(), room) })
	return s, room
}

// The hard rule: after a match has moved, the old owner's save must not land.
func TestSaveWithOldNumberIsRefused(t *testing.T) {
	s, room := testStore(t)
	ctx := context.Background()
	must(t, s.Create(ctx, room, 0, 50, []byte("start")))
	epoch, ok, err := s.Move(ctx, room, 1, 1)
	must(t, err)
	if !ok || epoch != 2 {
		t.Fatalf("move: ok=%v epoch=%d", ok, epoch)
	}
	accepted, _, err := s.Save(ctx, room, 2, 50, []byte("new owner"))
	must(t, err)
	if !accepted {
		t.Fatal("the owner's save was refused")
	}
	accepted, current, err := s.Save(ctx, room, 1, 50, []byte("old owner"))
	must(t, err)
	if accepted || current != 2 {
		t.Fatalf("stale save: accepted=%v current=%d", accepted, current)
	}
	m, err := s.Load(ctx, room)
	must(t, err)
	if string(m.State) != "new owner" || m.Writes != 3 || m.Refused != 1 {
		t.Fatalf("state=%q writes=%d refused=%d", m.State, m.Writes, m.Refused)
	}
}

func TestWithoutTheCheckTheOldStateWins(t *testing.T) {
	s, room := testStore(t)
	ctx := context.Background()
	s.skipFence = true
	must(t, s.Create(ctx, room, 0, 50, []byte("start")))
	_, _, err := s.Move(ctx, room, 1, 1)
	must(t, err)
	_, _, err = s.Save(ctx, room, 2, 50, []byte("new owner"))
	must(t, err)
	_, _, err = s.Save(ctx, room, 1, 50, []byte("old owner"))
	must(t, err)
	m, err := s.Load(ctx, room)
	must(t, err)
	if string(m.State) != "old owner" {
		t.Fatalf("expected the old state to overwrite, got %q", m.State)
	}
}

// Twenty attempts to take over the same match at once: one owner, one new number.
func TestOnlyOneServerCanTakeAMatchOver(t *testing.T) {
	s, room := testStore(t)
	ctx := context.Background()
	must(t, s.Create(ctx, room, 0, 50, []byte("start")))
	var wg sync.WaitGroup
	won := make(chan int, 20)
	for i := 0; i < 20; i++ {
		wg.Add(1)
		go func(owner int) {
			defer wg.Done()
			if _, ok, err := s.Move(ctx, room, 1, owner); err == nil && ok {
				won <- owner
			}
		}(1 + i%2)
	}
	wg.Wait()
	close(won)
	var winners []int
	for o := range won {
		winners = append(winners, o)
	}
	m, err := s.Load(ctx, room)
	must(t, err)
	if len(winners) != 1 || m.Owner != winners[0] || m.Epoch != 2 {
		t.Fatalf("winners=%v owner=%d epoch=%d", winners, m.Owner, m.Epoch)
	}
}

func must(t *testing.T, err error) {
	t.Helper()
	if err != nil {
		t.Fatal(err)
	}
}
