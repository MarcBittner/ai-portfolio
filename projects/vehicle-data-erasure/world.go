package main

import (
	"crypto/aes"
	"crypto/cipher"
	"crypto/rand"
	"fmt"
)

type Store struct {
	Spec
	Purpose string   `json:"purpose"`
	Fault   string   `json:"fault"`
	Records []Record `json:"-"`
}

type Record struct {
	Owner, VIN, Text string
	Sealed           []byte
}

type Owner struct {
	ID   string `json:"id"`
	Name string `json:"name"`
}

type keyID struct{ Owner, VIN string }

const (
	FaultNone    = "online"
	FaultOffline = "offline"
	FaultKeeps   = "keeps-data"
)

const (
	soldVIN  = "VIN-DEMO-4471"
	otherVIN = "VIN-DEMO-9020"
)

var owners = []Owner{{"own-dana", "Dana Ortiz"}, {"own-sam", "Sam Lee"}, {"own-priya", "Priya Nair"}}

var vehicles = map[string][]string{
	"own-dana":  {soldVIN},
	"own-sam":   {soldVIN},
	"own-priya": {otherVIN},
}

func classed(pairs ...string) []Field {
	var f []Field
	for i := 0; i < len(pairs); i += 2 {
		f = append(f, Field{pairs[i], pairs[i+1]})
	}
	return f
}

func newStores() []*Store {
	mk := func(name, purpose string, days int, enc bool, onErase, keepWhy string, fields []Field) *Store {
		return &Store{Spec: Spec{Name: name, RetentionDays: days, Encrypted: enc, OnErase: onErase, KeepReason: keepWhy, Fields: fields},
			Purpose: purpose, Fault: FaultNone}
	}
	return []*Store{
		mk("trip-history", "Where the car has driven", 365, true, Delete, "",
			classed("vin", Personal, "gps_trace", Location)),
		mk("voice-transcripts", "Commands spoken to the in-car assistant", 90, true, Delete, "",
			classed("vin", Personal, "transcript", Sensitive)),
		mk("phone-keys", "Phones that can unlock the car", 365, false, Delete, "",
			classed("vin", Personal, "device_name", Personal)),
		mk("marketing-profile", "Offers and email preferences", 365, false, Delete, "",
			classed("email", Personal, "interests", Personal)),
		mk("charging-bills", "Paid charging sessions", 2555, false, Deidentify, "tax records",
			classed("account", Personal, "amount", Public)),
		mk("safety-events", "Airbag and hard-braking events", 3650, false, Deidentify, "vehicle safety investigation",
			classed("vin", Personal, "event", Public)),
		mk("backup-archive", "Write-once copies of trips and voice", 365, true, Shred, "",
			classed("vin", Personal, "gps_trace", Location, "transcript", Sensitive)),
	}
}

var seed = map[string]map[string][]string{
	"own-dana": {
		"trip-history":      {"Home to Maple St school, 8:05", "Maple St to Harbor clinic, 14:30"},
		"voice-transcripts": {"\"Call Dr. Reyes\"", "\"Navigate home\""},
		"phone-keys":        {"Dana's phone"},
		"marketing-profile": {"dana@example.com, road trips"},
		"charging-bills":    {"$14.20 at Station 12"},
		"safety-events":     {"Hard braking, 41 mph"},
		"backup-archive":    {"Home to Maple St school, 8:05", "\"Call Dr. Reyes\""},
	},
	"own-sam": {
		"trip-history":      {"Dealer lot to Elm Ave, 17:10"},
		"voice-transcripts": {"\"Play the news\""},
		"phone-keys":        {"Sam's phone"},
		"backup-archive":    {"Dealer lot to Elm Ave, 17:10"},
	},
	"own-priya": {
		"trip-history":      {"Office to Pine Rd, 18:45"},
		"voice-transcripts": {"\"Text Arjun I'm late\""},
		"phone-keys":        {"Priya's phone"},
		"marketing-profile": {"priya@example.com, camping"},
		"charging-bills":    {"$9.75 at Station 3"},
		"backup-archive":    {"Office to Pine Rd, 18:45"},
	},
}

func (s *Service) reset() {
	s.stores, s.keys, s.requests, s.audit = newStores(), map[keyID][]byte{}, nil, nil
	for _, o := range owners {
		for _, vin := range vehicles[o.ID] {
			k := make([]byte, 32)
			must(rand.Read(k))
			s.keys[keyID{o.ID, vin}] = k
			for _, st := range s.stores {
				for _, text := range seed[o.ID][st.Name] {
					r := Record{Owner: o.ID, VIN: vin}
					if st.Encrypted {
						r.Sealed = seal(k, text)
					} else {
						r.Text = text
					}
					st.Records = append(st.Records, r)
				}
			}
		}
	}
}

func gcm(key []byte) cipher.AEAD {
	b := must(aes.NewCipher(key))
	return must(cipher.NewGCM(b))
}

func seal(key []byte, text string) []byte {
	g := gcm(key)
	nonce := make([]byte, g.NonceSize())
	must(rand.Read(nonce))
	return g.Seal(nonce, nonce, []byte(text), nil)
}

func (s *Service) open(r Record) (string, error) {
	if r.Sealed == nil {
		return r.Text, nil
	}
	k, ok := s.keys[keyID{r.Owner, r.VIN}]
	if !ok {
		return "", fmt.Errorf("key destroyed")
	}
	g := gcm(k)
	n := g.NonceSize()
	out, err := g.Open(nil, r.Sealed[:n], r.Sealed[n:], nil)
	return string(out), err
}

func must[T any](v T, err error) T {
	if err != nil {
		panic(err)
	}
	return v
}
