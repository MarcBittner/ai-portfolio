package solution

import (
	"errors"
	"fmt"
	"runtime"
	"testing"
	"time"
)

var errDown = errors.New("backend down")

func fetch(id int) (string, error) {
	if id == 0 {
		return "", errDown
	}
	time.Sleep(5 * time.Millisecond)
	return fmt.Sprint("v", id), nil
}

func TestUnit(t *testing.T) {
	out, err := FetchAll([]int{1, 2, 3}, fetch)
	if err != nil || len(out) != 3 || out[2] != "v3" {
		t.Fatalf("got %v %v", out, err)
	}
	if _, err := FetchAll([]int{1, 0, 2}, fetch); !errors.Is(err, errDown) {
		t.Fatalf("error not returned: %v", err)
	}
}

func TestLeak(t *testing.T) {
	before := runtime.NumGoroutine()
	for i := 0; i < 100; i++ {
		_, _ = FetchAll([]int{0, 1, 2, 3, 4}, fetch)
	}
	time.Sleep(200 * time.Millisecond)
	if left := runtime.NumGoroutine() - before; left > 2 {
		t.Fatalf("%d goroutines still blocked after 100 calls that returned an error", left)
	}
}
