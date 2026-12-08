package ledger

import (
	"encoding/binary"
	"errors"
	"hash/crc32"
	"time"
)

type Kind uint8

const (
	Earn Kind = iota + 1
	Burn
	Expire
	Reverse
	Void
)

func (k Kind) String() string {
	switch k {
	case Earn:
		return "earn"
	case Burn:
		return "burn"
	case Expire:
		return "expire"
	case Reverse:
		return "reverse"
	case Void:
		return "void"
	}
	return "?"
}

// Points is the signed effect on the balance: earn > 0, burn/expire < 0,
// reverse is the negation of the entry it cancels, void is 0.
type Entry struct {
	ID     uint64
	Day    int32
	Kind   Kind
	Member uint32
	Points int64
	Ref    uint64
	Key    string
}

const (
	ExpiryDays = 365
	AsOf       = 540
)

var epoch = time.Date(2025, 1, 1, 0, 0, 0, 0, time.UTC)

func DayDate(d int32) string { return epoch.AddDate(0, 0, int(d)).Format("2006-01-02") }

const fixedLen = 8 + 4 + 1 + 4 + 8 + 8 + 1

var ErrCorrupt = errors.New("ledger: corrupt frame")

// Frame: [payloadLen u32][crc32 u32][payload].
func encode(e Entry) []byte {
	pl := make([]byte, fixedLen+len(e.Key))
	binary.LittleEndian.PutUint64(pl[0:], e.ID)
	binary.LittleEndian.PutUint32(pl[8:], uint32(e.Day))
	pl[12] = byte(e.Kind)
	binary.LittleEndian.PutUint32(pl[13:], e.Member)
	binary.LittleEndian.PutUint64(pl[17:], uint64(e.Points))
	binary.LittleEndian.PutUint64(pl[25:], e.Ref)
	pl[33] = byte(len(e.Key))
	copy(pl[34:], e.Key)
	out := make([]byte, 8+len(pl))
	binary.LittleEndian.PutUint32(out[0:], uint32(len(pl)))
	binary.LittleEndian.PutUint32(out[4:], crc32.ChecksumIEEE(pl))
	copy(out[8:], pl)
	return out
}

func decode(b []byte) (Entry, int, error) {
	if len(b) < 8 {
		return Entry{}, 0, ErrCorrupt
	}
	n := int(binary.LittleEndian.Uint32(b[0:]))
	if n < fixedLen || len(b) < 8+n {
		return Entry{}, 0, ErrCorrupt
	}
	pl := b[8 : 8+n]
	if crc32.ChecksumIEEE(pl) != binary.LittleEndian.Uint32(b[4:]) {
		return Entry{}, 0, ErrCorrupt
	}
	kl := int(pl[33])
	if fixedLen+kl != n {
		return Entry{}, 0, ErrCorrupt
	}
	return Entry{
		ID:     binary.LittleEndian.Uint64(pl[0:]),
		Day:    int32(binary.LittleEndian.Uint32(pl[8:])),
		Kind:   Kind(pl[12]),
		Member: binary.LittleEndian.Uint32(pl[13:]),
		Points: int64(binary.LittleEndian.Uint64(pl[17:])),
		Ref:    binary.LittleEndian.Uint64(pl[25:]),
		Key:    string(pl[34 : 34+kl]),
	}, 8 + n, nil
}

func EncodedSize(e Entry) int { return len(encode(e)) }
