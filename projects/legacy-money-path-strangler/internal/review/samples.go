package review

type Sample struct {
	ID     string   `json:"id"`
	Title  string   `json:"title"`
	Code   string   `json:"code"`
	Expect []string `json:"expect"`
	Want   string   `json:"want"`
}

func Samples() []Sample {
	return []Sample{
		{"A", "Agent draft: pays with a float, no retry guard", `type Booking struct {
	Ref         string
	TotalAmount float64
}

func Pay(c *Processor, b Booking) error {
	_, err := c.Charge(b.Ref, b.TotalAmount)
	return err
}`, []string{"MP-1", "MP-2"}, "discard"},
		{"B", "Agent draft: sound design, drops the charge error", `func Pay(c *Processor, s *Store, idemKey string, amountMinor int64) error {
	if s.Seen(idemKey) {
		return nil
	}
	_, _ = c.Charge(idemKey, amountMinor)
	s.Remember(idemKey)
	return nil
}`, []string{"MP-3"}, "patch"},
		{"C", "Agent draft: integer cents, key checked, error returned", `var latencyMs float64

func Pay(c *Processor, s *Store, idemKey string, amountMinor int64) error {
	if s.Seen(idemKey) {
		return nil
	}
	if _, err := c.Charge(idemKey, amountMinor); err != nil {
		return err
	}
	s.Remember(idemKey)
	return nil
}`, []string{}, "review"},
	}
}
