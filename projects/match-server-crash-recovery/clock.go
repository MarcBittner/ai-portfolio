package main

import "golang.org/x/sys/unix"

// monoMs reads the machine's steady clock, shared by all processes. The wall
// clock can step by seconds, which would make a live server look silent.
func monoMs() int64 {
	var ts unix.Timespec
	_ = unix.ClockGettime(unix.CLOCK_MONOTONIC, &ts)
	return ts.Nano() / 1e6
}
