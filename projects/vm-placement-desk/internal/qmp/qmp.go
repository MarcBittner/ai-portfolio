// Package qmp is a small client for the QEMU Machine Protocol.
package qmp

import (
	"bufio"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"sync"
	"time"
)

type Line struct {
	Dir  string `json:"dir"` // ">" sent, "<" received
	JSON string `json:"json"`
}

type reply struct {
	Return json.RawMessage `json:"return"`
	Error  *struct {
		Class string `json:"class"`
		Desc  string `json:"desc"`
	} `json:"error"`
	Event string          `json:"event"`
	QMP   json.RawMessage `json:"QMP"`
}

type Client struct {
	mu      sync.Mutex
	w       io.Writer
	replies chan reply
	log     func(Line)
	Timeout time.Duration
}

// New waits for the greeting and leaves capabilities negotiation mode.
func New(r io.Reader, w io.Writer, log func(Line), timeout time.Duration) (*Client, error) {
	c := &Client{w: w, replies: make(chan reply, 8), log: log, Timeout: timeout}
	greeting := make(chan struct{})
	go c.read(r, greeting)
	select {
	case <-greeting:
	case <-time.After(timeout):
		return nil, errors.New("qmp: no greeting from QEMU")
	}
	if _, err := c.Execute("qmp_capabilities", nil); err != nil {
		return nil, err
	}
	return c, nil
}

func (c *Client) read(r io.Reader, greeting chan struct{}) {
	defer close(c.replies)
	s := bufio.NewScanner(r)
	s.Buffer(make([]byte, 64<<10), 1<<20)
	for s.Scan() {
		var m reply
		if json.Unmarshal(s.Bytes(), &m) != nil {
			continue
		}
		switch {
		case m.QMP != nil:
			c.log(Line{"<", s.Text()})
			close(greeting)
		case m.Event != "":
			c.log(Line{"<", s.Text()})
		default:
			c.log(Line{"<", s.Text()})
			c.replies <- m
		}
	}
}

// Execute sends one command and waits for its reply.
func (c *Client) Execute(command string, args map[string]any) (json.RawMessage, error) {
	c.mu.Lock()
	defer c.mu.Unlock()
	msg := map[string]any{"execute": command}
	if args != nil {
		msg["arguments"] = args
	}
	b, err := json.Marshal(msg)
	if err != nil {
		return nil, err
	}
	c.log(Line{">", string(b)})
	if _, err := c.w.Write(append(b, '\n')); err != nil {
		return nil, fmt.Errorf("qmp %s: %w", command, err)
	}
	select {
	case m, ok := <-c.replies:
		if !ok {
			return nil, fmt.Errorf("qmp %s: QEMU closed the monitor", command)
		}
		if m.Error != nil {
			return nil, fmt.Errorf("qmp %s: %s", command, m.Error.Desc)
		}
		return m.Return, nil
	case <-time.After(c.Timeout):
		return nil, fmt.Errorf("qmp %s: timed out", command)
	}
}
