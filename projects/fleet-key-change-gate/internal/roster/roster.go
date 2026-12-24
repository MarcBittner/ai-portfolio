// Package roster is the invented fleet: 60 sensors at 8 customers.
package roster

import (
	"fmt"
	"strings"
	"time"
)

type Kind string

const (
	Normal     Kind = "normal"
	Sleeper    Kind = "sleeper"
	Manual     Kind = "manual"
	SmallSpool Kind = "small_spool"
	WrongClock Kind = "wrong_clock"
)

type Sensor struct {
	Name     string
	Customer string
	Kind     Kind
	// Partner sensors have their users in another Terraform module.
	Partner bool
	CheckIn time.Duration
	// KeyID is the key the fleet starts with. The sample plans carry the same ids.
	KeyID      string
	SpoolLimit int64
	ClockError time.Duration
}

const SleepFor = 240 * time.Second

var customers = []struct {
	code, name string
	count      int
	partner    bool
}{
	{"harbor", "Harbor County Water", 9, false},
	{"quill", "Quillfeather Savings", 8, false},
	{"mesa", "Tall Mesa Hospitals", 8, false},
	{"tern", "Ternwick Ferries", 8, false},
	{"pine", "Pinehollow Schools", 8, false},
	{"lark", "Larkmoor Power", 7, true},
	{"oster", "Osterfen Rail", 6, true},
	{"cinder", "Cinder Vale College", 6, true},
}

var awkward = map[string]Kind{
	"tern-05": Sleeper, "quill-03": Manual, "mesa-04": SmallSpool, "pine-02": WrongClock,
}

func All() []Sensor {
	var out []Sensor
	for _, c := range customers {
		for n := 1; n <= c.count; n++ {
			s := Sensor{
				Name:       fmt.Sprintf("%s-%02d", c.code, n),
				Customer:   c.name,
				Kind:       Normal,
				Partner:    c.partner,
				CheckIn:    time.Duration(6+len(out)%7) * time.Second,
				KeyID:      fmt.Sprintf("DEMO%s%02dA", strings.ToUpper(c.code), n),
				SpoolLimit: 256 << 10,
			}
			if k, ok := awkward[s.Name]; ok {
				s.Kind = k
			}
			switch s.Kind {
			case SmallSpool:
				s.SpoolLimit = 5 << 10
			case WrongClock:
				s.ClockError = 95 * time.Second
			}
			out = append(out, s)
		}
	}
	return out
}

// UserName is the name of the sensor's user before any change.
func (s Sensor) UserName() string {
	if s.Partner {
		return "partner-" + s.Name
	}
	return "ingest-" + s.Name
}
