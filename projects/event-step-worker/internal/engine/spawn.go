package engine

import (
	"io"
	"os"
	"os/exec"
	"sync"
)

// ProcessSpawner runs the worker as a real child process; Kill is SIGKILL.
func ProcessSpawner(path string, args []string, env []string) Spawner {
	return func() (*Proc, error) {
		cmd := exec.Command(path, args...)
		cmd.Env = env
		cmd.Stderr = os.Stderr
		in, err := cmd.StdinPipe()
		if err != nil {
			return nil, err
		}
		r, w := io.Pipe()
		cmd.Stdout = w
		if err := cmd.Start(); err != nil {
			return nil, err
		}
		go func() {
			_ = cmd.Wait()
			w.Close()
		}()
		var once sync.Once
		return &Proc{In: in, Out: r, PID: cmd.Process.Pid, Kill: func() {
			once.Do(func() { _ = cmd.Process.Kill() })
		}}, nil
	}
}
