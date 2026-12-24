// Package guest builds the disk a demo VM boots.
package guest

import (
	_ "embed"
	"encoding/binary"
)

//go:embed boot.bin
var boot []byte

const (
	CounterAddr = 0x8000
	pagesAt     = 496
	delayAt     = 500
	PagesPerMB  = 256
)

// Image returns a floppy image whose guest keeps rewriting busyMB of memory.
func Image(busyMB, delay int) []byte {
	img := make([]byte, 1440*1024)
	copy(img, boot)
	binary.LittleEndian.PutUint32(img[pagesAt:], uint32(max(busyMB, 1)*PagesPerMB))
	binary.LittleEndian.PutUint32(img[delayAt:], uint32(max(delay, 0)))
	return img
}
