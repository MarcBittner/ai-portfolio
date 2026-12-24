package rating

import (
	"context"
	"log"
	"os"
	"os/exec"
	"time"
)

// Supervise starts the invoice service and starts it again when it stops, until ctx ends.
func Supervise(ctx context.Context, command []string, addr string) {
	for ctx.Err() == nil {
		cmd := exec.CommandContext(ctx, command[0], command[1:]...)
		cmd.Env = append(os.Environ(), "RATING_ADDR="+addr)
		cmd.Stdout, cmd.Stderr = os.Stdout, os.Stderr
		// The service exits when this pipe closes, so it cannot outlive us.
		pipe, err := cmd.StdinPipe()
		if err == nil {
			err = cmd.Run()
			pipe.Close()
		}
		if ctx.Err() != nil {
			return
		}
		log.Printf("invoice service stopped (%v), starting it again", err)
		select {
		case <-ctx.Done():
		case <-time.After(500 * time.Millisecond):
		}
	}
}
