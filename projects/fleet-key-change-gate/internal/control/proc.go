package control

import (
	"log"
	"os"
	"os/exec"
	"strconv"
	"strings"
	"sync"
	"syscall"
	"time"
)

// proc keeps one child process alive while it is wanted.
type proc struct {
	name string
	args []string
	env  []string

	mu       sync.Mutex
	cmd      *exec.Cmd
	done     chan struct{}
	wanted   bool
	restarts int
}

func (p *proc) start() {
	p.mu.Lock()
	defer p.mu.Unlock()
	if p.wanted {
		return
	}
	p.wanted = true
	p.spawn()
}

func (p *proc) spawn() {
	c := exec.Command(p.args[0], p.args[1:]...)
	c.Env = append(os.Environ(), p.env...)
	c.Stdout, c.Stderr = os.Stdout, os.Stderr
	done := make(chan struct{})
	p.cmd, p.done = c, done
	if err := c.Start(); err != nil {
		log.Printf("%s does not start: %v", p.name, err)
		p.cmd = nil
		close(done)
		return
	}
	go func() {
		err := c.Wait()
		close(done)
		p.mu.Lock()
		defer p.mu.Unlock()
		if p.cmd != c || !p.wanted {
			return
		}
		log.Printf("%s ended by itself (%v), starting it again", p.name, err)
		p.restarts++
		time.AfterFunc(time.Second, func() {
			p.mu.Lock()
			defer p.mu.Unlock()
			if p.wanted && p.cmd == c {
				p.spawn()
			}
		})
	}()
}

// kill ends the process at once, without a chance to tidy up.
func (p *proc) kill() {
	p.mu.Lock()
	p.wanted = false
	c, done := p.cmd, p.done
	p.mu.Unlock()
	if c != nil && c.Process != nil {
		c.Process.Signal(syscall.SIGKILL)
		<-done
	}
}

type Process struct {
	Name     string  `json:"name"`
	MB       float64 `json:"mb"`
	Restarts int     `json:"restarts"`
	Running  bool    `json:"running"`
}

func (p *proc) info() Process {
	p.mu.Lock()
	defer p.mu.Unlock()
	out := Process{Name: p.name, Restarts: p.restarts}
	if p.cmd != nil && p.cmd.Process != nil && p.wanted {
		out.MB = rss(strconv.Itoa(p.cmd.Process.Pid))
		out.Running = out.MB > 0
	}
	return out
}

// rss reads the resident memory of a process in MB.
func rss(pid string) float64 {
	b, err := os.ReadFile("/proc/" + pid + "/status")
	if err != nil {
		return 0
	}
	for line := range strings.Lines(string(b)) {
		if f := strings.Fields(line); len(f) >= 2 && f[0] == "VmRSS:" {
			kb, _ := strconv.ParseFloat(f[1], 64)
			return kb / 1024
		}
	}
	return 0
}
