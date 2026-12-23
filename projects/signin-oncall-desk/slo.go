package main

import (
	"fmt"
	"strings"
)

const (
	Objective  = 0.999
	budgetRate = 1 - Objective
	history    = 360
	monthMins  = 30 * 24 * 60
)

// Rule is one multi-window burn-rate alert. Both windows must exceed Burn, so an
// alert needs sustained damage to fire and stops soon after the damage does.
type Rule struct {
	Name        string
	Severity    string
	Long, Short int
	Burn        float64
}

// Rules drive both the pager in this program and the exported alert rules.
var Rules = []Rule{
	{Name: "FastBurn", Severity: "page", Long: 60, Short: 5, Burn: 14.4},
	{Name: "SlowBurn", Severity: "page", Long: 360, Short: 30, Burn: 6},
}

// Minute is one minute of traffic on one endpoint in one region.
type Minute struct{ Requests, Failed int }

// Burn is the error ratio of the last n minutes divided by the allowed ratio.
func Burn(s []Minute, n int) float64 {
	if n > len(s) {
		n = len(s)
	}
	req, bad := 0, 0
	for _, m := range s[len(s)-n:] {
		req += m.Requests
		bad += m.Failed
	}
	if req == 0 {
		return 0
	}
	return float64(bad) / float64(req) / budgetRate
}

// Firing returns the rules whose two windows are both over the threshold.
func Firing(s []Minute) []Rule {
	var out []Rule
	for _, r := range Rules {
		if Burn(s, r.Long) > r.Burn && Burn(s, r.Short) > r.Burn {
			out = append(out, r)
		}
	}
	return out
}

// Terraform renders the rules as a PrometheusRule managed by Terraform.
func Terraform() string {
	window := func(m int) string {
		if m%60 == 0 {
			return fmt.Sprintf("%dh", m/60)
		}
		return fmt.Sprintf("%dm", m)
	}
	ratio := func(w string) string {
		return fmt.Sprintf(`sum by (region, endpoint) (rate(signin_requests_total{code=~\"5..\"}[%s])) / sum by (region, endpoint) (rate(signin_requests_total[%s]))`, w, w)
	}
	var b strings.Builder
	b.WriteString(`# Generated from the same Go rule table the pager uses. Objective: 99.9% of sign-in requests succeed.
resource "kubernetes_manifest" "signin_burn_rate" {
  manifest = {
    apiVersion = "monitoring.coreos.com/v1"
    kind       = "PrometheusRule"
    metadata   = { name = "signin-burn-rate", namespace = "monitoring" }
    spec = {
      groups = [{
        name = "signin-slo"
        rules = [
`)
	for _, r := range Rules {
		limit := fmt.Sprintf("%.4f", r.Burn*budgetRate)
		fmt.Fprintf(&b, `          {
            alert  = "Signin%s"
            expr   = "%s > %s and %s > %s"
            labels = { severity = "%s" }
          },
`, r.Name, ratio(window(r.Long)), limit, ratio(window(r.Short)), limit, r.Severity)
	}
	b.WriteString(`        ]
      }]
    }
  }
}
`)
	return b.String()
}
