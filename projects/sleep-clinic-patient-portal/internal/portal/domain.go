package portal

import (
	"fmt"
	"math"
	"sort"
	"sync"
	"time"
)

type Night struct {
	Date         string
	LatencyMin   int
	AwakeMin     int
	SleepMin     int
	TimeInBedMin int
	Mood         int
}

func (n Night) Efficiency() float64 {
	if n.TimeInBedMin == 0 {
		return 0
	}
	return round1(100 * float64(n.SleepMin) / float64(n.TimeInBedMin))
}

type Patient struct {
	ID             string
	Name           string
	Program        string
	WindowMin      int
	Nights         []Night
	ReviewRequest  bool
	ClinicianNotes []string
}

type Summary struct {
	Nights        int
	AvgEfficiency float64
	AvgLatency    float64
	AvgSleepMin   float64
	LowStreak     int
	Stage         string
	Advice        string
	WindowChange  int
}

func round1(f float64) float64 { return math.Round(f*10) / 10 }

// Summarize applies a sleep-restriction rule to the last seven nights: below 85% average efficiency the
// time-in-bed window shrinks by 15 minutes, 90% or better widens it, and three nights under 80% go to a clinician.
func Summarize(nights []Night) Summary {
	if len(nights) > 7 {
		nights = nights[len(nights)-7:]
	}
	s := Summary{Nights: len(nights)}
	if len(nights) == 0 {
		s.Stage, s.Advice = "no-data", "Log a night to get a first recommendation."
		return s
	}
	var eff, lat, slp float64
	for _, n := range nights {
		eff += n.Efficiency()
		lat += float64(n.LatencyMin)
		slp += float64(n.SleepMin)
	}
	c := float64(len(nights))
	s.AvgEfficiency, s.AvgLatency, s.AvgSleepMin = round1(eff/c), round1(lat/c), round1(slp/c)
	for i := len(nights) - 1; i >= 0 && nights[i].Efficiency() < 80; i-- {
		s.LowStreak++
	}
	switch {
	case s.LowStreak >= 3:
		s.Stage, s.WindowChange = "clinician-review", 0
		s.Advice = "Three low nights in a row. Your care team will look at your diary before any change to your schedule."
	case len(nights) < 5:
		s.Stage = "collecting"
		s.Advice = fmt.Sprintf("%d of 5 nights logged. Keep logging before the schedule changes.", len(nights))
	case s.AvgEfficiency >= 90:
		s.Stage, s.WindowChange = "widen", 15
		s.Advice = "You are sleeping most of the time you spend in bed. Go to bed 15 minutes earlier this week."
	case s.AvgEfficiency >= 85:
		s.Stage = "hold"
		s.Advice = "Your schedule is working. Keep the same bedtime and wake time this week."
	default:
		s.Stage, s.WindowChange = "tighten", -15
		s.Advice = "You spend more time awake in bed than is helpful. Go to bed 15 minutes later this week."
	}
	return s
}

type QueueItem struct {
	Patient  *Patient
	Reason   string
	Severity int
}

type Store struct {
	mu       sync.Mutex
	patients []*Patient
}

func NewStore() *Store {
	return &Store{patients: seed()}
}

func nights(start time.Time, rows [][5]int) []Night {
	out := make([]Night, len(rows))
	for i, r := range rows {
		out[i] = Night{Date: start.AddDate(0, 0, i).Format("2006-01-02"), LatencyMin: r[0], AwakeMin: r[1], SleepMin: r[2], TimeInBedMin: r[3], Mood: r[4]}
	}
	return out
}

func seed() []*Patient {
	start := time.Date(2026, 12, 1, 0, 0, 0, 0, time.UTC)
	return []*Patient{
		{ID: "p1", Name: "Maya R.", Program: "Insomnia program, week 3", WindowMin: 450, Nights: nights(start, [][5]int{
			{20, 25, 395, 450, 3}, {15, 20, 405, 450, 4}, {12, 15, 415, 450, 4}, {10, 12, 420, 450, 4}, {12, 10, 425, 450, 5}, {8, 10, 428, 450, 5}, {10, 8, 430, 450, 5}})},
		{ID: "p2", Name: "Dev K.", Program: "Insomnia program, week 1", WindowMin: 480, Nights: nights(start, [][5]int{
			{30, 40, 390, 480, 3}, {35, 45, 380, 480, 3}, {40, 50, 365, 480, 2}, {45, 60, 330, 480, 2}, {50, 70, 300, 480, 2}, {55, 75, 290, 480, 1}, {60, 80, 280, 480, 1}})},
		{ID: "p3", Name: "Lena S.", Program: "Sleep and presentation anxiety, week 2", WindowMin: 450, Nights: nights(start, [][5]int{
			{25, 35, 370, 450, 3}, {30, 30, 375, 450, 3}, {20, 30, 380, 450, 3}, {30, 25, 378, 450, 4}, {25, 28, 382, 450, 3}, {22, 30, 380, 450, 4}})},
	}
}

func (s *Store) Patients() []*Patient {
	s.mu.Lock()
	defer s.mu.Unlock()
	out := make([]*Patient, len(s.patients))
	for i, p := range s.patients {
		out[i] = clonePatient(p)
	}
	return out
}

func clonePatient(p *Patient) *Patient {
	c := *p
	c.Nights = append([]Night(nil), p.Nights...)
	c.ClinicianNotes = append([]string(nil), p.ClinicianNotes...)
	return &c
}

func (s *Store) Patient(id string) (*Patient, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	p := s.find(id)
	if p == nil {
		return nil, fmt.Errorf("no patient %q", id)
	}
	return clonePatient(p), nil
}

func (s *Store) find(id string) *Patient {
	for _, p := range s.patients {
		if p.ID == id {
			return p
		}
	}
	return nil
}

func (n Night) Validate() error {
	switch {
	case n.TimeInBedMin < 60 || n.TimeInBedMin > 840:
		return fmt.Errorf("timeInBedMin must be between 60 and 840")
	case n.SleepMin < 0 || n.SleepMin > n.TimeInBedMin:
		return fmt.Errorf("sleepMin cannot be negative or longer than time in bed")
	case n.LatencyMin < 0 || n.AwakeMin < 0 || n.LatencyMin+n.AwakeMin+n.SleepMin > n.TimeInBedMin+30:
		return fmt.Errorf("latency, awake time and sleep do not fit in the time in bed")
	case n.Mood < 1 || n.Mood > 5:
		return fmt.Errorf("mood must be 1 to 5")
	}
	if _, err := time.Parse("2006-01-02", n.Date); err != nil {
		return fmt.Errorf("date must look like 2026-12-08")
	}
	return nil
}

func (s *Store) LogNight(id string, n Night) (*Patient, error) {
	if err := n.Validate(); err != nil {
		return nil, err
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	p := s.find(id)
	if p == nil {
		return nil, fmt.Errorf("no patient %q", id)
	}
	for i, e := range p.Nights {
		if e.Date == n.Date {
			p.Nights[i] = n
			return clonePatient(p), nil
		}
	}
	p.Nights = append(p.Nights, n)
	sort.Slice(p.Nights, func(i, j int) bool { return p.Nights[i].Date < p.Nights[j].Date })
	return clonePatient(p), nil
}

func (s *Store) RequestReview(id string) (*Patient, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	p := s.find(id)
	if p == nil {
		return nil, fmt.Errorf("no patient %q", id)
	}
	p.ReviewRequest = true
	return clonePatient(p), nil
}

func (s *Store) ResolveReview(id, note string) (*Patient, error) {
	if note == "" {
		return nil, fmt.Errorf("a clinician note is required")
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	p := s.find(id)
	if p == nil {
		return nil, fmt.Errorf("no patient %q", id)
	}
	p.ReviewRequest = false
	p.ClinicianNotes = append(p.ClinicianNotes, note)
	return clonePatient(p), nil
}

// Queue lists patients a clinician should open first: a low-efficiency streak outranks a patient-requested review.
func (s *Store) Queue() []QueueItem {
	var out []QueueItem
	for _, p := range s.Patients() {
		sm := Summarize(p.Nights)
		switch {
		case sm.LowStreak >= 3:
			out = append(out, QueueItem{p, fmt.Sprintf("%d nights in a row under 80%% sleep efficiency", sm.LowStreak), 100 + sm.LowStreak})
		case p.ReviewRequest:
			out = append(out, QueueItem{p, "Patient asked for a review", 50})
		}
	}
	sort.SliceStable(out, func(i, j int) bool { return out[i].Severity > out[j].Severity })
	return out
}
