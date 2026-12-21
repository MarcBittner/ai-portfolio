package posdesk

import "time"

func Check(s Sale, now time.Time) (rule, detail string) {
	switch {
	case s.Qty <= 0:
		return "bad-quantity", "quantity must be positive, got " + itoa(s.Qty)
	case s.Cents <= 0:
		return "zero-price", "line total must be positive"
	}
	if _, ok := Skus[s.SKU]; !ok {
		return "unmapped-sku", "SKU " + s.SKU + " has no recipe or bottle mapping"
	}
	if s.At.After(now) {
		return "bad-timestamp", "timestamp " + s.At.Format("2006-01-02") + " is in the future"
	}
	if now.Sub(s.At) > 400*24*time.Hour {
		return "bad-timestamp", "timestamp is more than 400 days old"
	}
	return "", ""
}

func itoa(n int) string {
	if n == 0 {
		return "0"
	}
	neg := n < 0
	if neg {
		n = -n
	}
	var b []byte
	for n > 0 {
		b = append([]byte{byte('0' + n%10)}, b...)
		n /= 10
	}
	if neg {
		b = append([]byte{'-'}, b...)
	}
	return string(b)
}
