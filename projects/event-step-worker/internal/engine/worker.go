package engine

import (
	"bufio"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"sync"
)

type fatalError struct{ error }

// Fatal marks an error that retrying cannot fix.
func Fatal(err error) error { return fatalError{err} }

type errStop struct{}

// Func is a workflow. Every side effect and every non-deterministic call must
// happen inside ctx.Step, because the function body is replayed from the top.
type Func func(ctx *Ctx) error

type Ctx struct {
	Job  Job
	send func(Msg)
	die  func()
}

// Step runs fn once. A journaled result is returned without calling fn again.
func Step[T any](c *Ctx, id string, fn func() (T, error)) T {
	var out T
	if raw, ok := c.Job.Memo[id]; ok {
		if err := json.Unmarshal(raw, &out); err == nil {
			return out
		}
	}
	attempt := c.Job.Attempt[id] + 1
	c.send(Msg{Type: "start", Step: id, Attempt: attempt})
	chaos := c.Job.Chaos
	var err error
	switch {
	case chaos.Step == id && chaos.Kind == "fatal":
		err = Fatal(errors.New("422 invalid recipient: retrying cannot help"))
	case chaos.Step == id && chaos.Kind == "flaky" && attempt <= chaos.N:
		err = fmt.Errorf("503 upstream unavailable (injected, attempt %d)", attempt)
	default:
		out, err = fn()
	}
	// The worst moment to die: work done, result not yet journaled.
	if err == nil && chaos.Step == id && chaos.Kind == "crash" && attempt == 1 {
		c.send(Msg{Type: "crash", Step: id, Attempt: attempt})
		c.die()
		panic(errStop{})
	}
	if err != nil {
		var f fatalError
		c.send(Msg{Type: "fail", Step: id, Attempt: attempt, Error: err.Error(), Fatal: errors.As(err, &f)})
		panic(errStop{})
	}
	raw, _ := json.Marshal(out)
	c.send(Msg{Type: "done", Step: id, Attempt: attempt, Result: raw})
	return out
}

// Effect asks the outside world to do something, once per key.
func (c *Ctx) Effect(step, text string) {
	c.send(Msg{Type: "effect", Step: step, Key: c.Job.Run + "/" + step, Text: text})
}

// Serve reads jobs from in and runs them concurrently until in closes.
func Serve(in io.Reader, out io.Writer, funcs map[string]Func, die func()) error {
	var mu sync.Mutex
	enc := json.NewEncoder(out)
	var wg sync.WaitGroup
	sc := bufio.NewScanner(in)
	sc.Buffer(make([]byte, 64<<10), 1<<20)
	for sc.Scan() {
		var job Job
		if err := json.Unmarshal(sc.Bytes(), &job); err != nil {
			return err
		}
		wg.Add(1)
		go func() {
			defer wg.Done()
			c := &Ctx{Job: job, die: die, send: func(m Msg) {
				m.Run = job.Run
				mu.Lock()
				defer mu.Unlock()
				_ = enc.Encode(m)
			}}
			defer func() {
				switch r := recover(); r.(type) {
				case nil, errStop:
				default:
					c.send(Msg{Type: "fail", Step: "function", Error: fmt.Sprint(r), Fatal: true})
				}
			}()
			f, ok := funcs[job.Event.Name]
			if !ok {
				c.send(Msg{Type: "fail", Step: "function", Error: "no function for event " + job.Event.Name, Fatal: true})
				return
			}
			if err := f(c); err != nil {
				c.send(Msg{Type: "fail", Step: "function", Error: err.Error(), Fatal: true})
				return
			}
			c.send(Msg{Type: "finished"})
		}()
	}
	wg.Wait()
	return sc.Err()
}
