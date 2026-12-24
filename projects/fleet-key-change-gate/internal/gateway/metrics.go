package gateway

import (
	"net/http"
	"time"

	"github.com/prometheus/client_golang/prometheus"
	"github.com/prometheus/client_golang/prometheus/collectors"
	"github.com/prometheus/client_golang/prometheus/promhttp"

	"fleetgate/internal/ledger"
)

func desc(name, help string, labels ...string) *prometheus.Desc {
	return prometheus.NewDesc("gateway_"+name, help, labels, nil)
}

var (
	dKeyUsed    = desc("key_last_used_timestamp_seconds", "When a key last signed an accepted request.", "sensor", "customer", "key_id")
	dKeyOld     = desc("key_superseded_timestamp_seconds", "When a newer key of the same sensor was made.", "sensor", "customer", "key_id")
	dAccepted   = desc("sensor_last_accepted_timestamp_seconds", "When a batch of the sensor was last accepted.", "sensor", "customer")
	dMaxSilence = desc("sensor_max_silence_seconds", "How long the sensor may be quiet.", "sensor", "customer")
	dCheckIn    = desc("sensor_check_in_seconds", "How often the sensor asks for new settings.", "sensor", "customer")
	dDelay      = desc("sensor_delay_seconds", "Age of the newest record that arrived.", "sensor", "customer")
	dSpool      = desc("sensor_spool_bytes", "Spool size in the last accepted batch.", "sensor", "customer")
	dSpoolLimit = desc("sensor_spool_limit_bytes", "Size limit of the spool.", "sensor", "customer")
	dSpoolRate  = desc("sensor_spool_growth_bytes_per_second", "How fast the sensor writes evidence.", "sensor", "customer")
	dGaps       = desc("open_gaps", "Streams with evidence that has not arrived.", "sensor", "customer")
	dRejects    = desc("rejects_total", "Refused requests by reason.", "reason")
	dRecords    = desc("records", "Records in the ledger by outcome.", "outcome")
	dThrottled  = desc("throttled_total", "Requests answered with 429.")
	dInflight   = desc("batches_in_flight", "Batches being handled now.")
)

type collector struct{ g *Gateway }

func (c collector) Describe(ch chan<- *prometheus.Desc) { prometheus.DescribeByCollect(c, ch) }

func (c collector) Collect(ch chan<- prometheus.Metric) {
	g := c.g
	g.mu.Lock()
	defer g.mu.Unlock()
	now := g.now()
	send := func(d *prometheus.Desc, v float64, labels ...string) {
		ch <- prometheus.MustNewConstMetric(d, prometheus.GaugeValue, v, labels...)
	}
	unix := func(t time.Time) float64 { return float64(t.UnixMilli()) / 1000 }
	open := map[string]int{}
	for _, gap := range g.mem.book.Gaps {
		if !gap.Closed() {
			open[gap.Sensor]++
		}
	}
	outcome := map[string]int64{"received": 0, "late": 0, "lost": 0, "repeated": 0}
	for _, s := range g.sorted() {
		for _, k := range g.keysOf(s.Name) {
			if !k.LastUsed.IsZero() {
				send(dKeyUsed, unix(k.LastUsed), s.Name, s.Customer, k.ID)
			}
			if !k.Superseded.IsZero() {
				send(dKeyOld, unix(k.Superseded), s.Name, s.Customer, k.ID)
			}
		}
		contact := g.mem.book.Contacts[s.Name]
		if contact == nil || contact.Last.IsZero() {
			continue
		}
		send(dAccepted, unix(contact.Last), s.Name, s.Customer)
		send(dMaxSilence, contact.Silence.Seconds(), s.Name, s.Customer)
		send(dCheckIn, s.CheckIn.Seconds(), s.Name, s.Customer)
		send(dDelay, g.mem.book.Delay(s.Name, now).Seconds(), s.Name, s.Customer)
		send(dSpool, float64(s.SpoolBytes), s.Name, s.Customer)
		send(dSpoolLimit, float64(s.SpoolLimit), s.Name, s.Customer)
		send(dSpoolRate, s.SpoolRate, s.Name, s.Customer)
		send(dGaps, float64(open[s.Name]), s.Name, s.Customer)
		for name := range streams {
			if x := g.mem.book.Streams[ledger.Key{Sensor: s.Name, Stream: name}]; x != nil {
				outcome["received"] += x.Received.Count()
				outcome["late"] += x.Late
				outcome["lost"] += x.LostRecords().Count()
				outcome["repeated"] += x.Duplicates
			}
		}
	}
	for k, v := range outcome {
		send(dRecords, float64(v), k)
	}
	for reason, n := range g.rejects {
		ch <- prometheus.MustNewConstMetric(dRejects, prometheus.CounterValue, float64(n), reason)
	}
	ch <- prometheus.MustNewConstMetric(dThrottled, prometheus.CounterValue, float64(g.throttled))
	send(dInflight, float64(len(g.inflight)))
}

func (g *Gateway) metrics() http.Handler {
	r := prometheus.NewRegistry()
	r.MustRegister(collector{g}, collectors.NewProcessCollector(collectors.ProcessCollectorOpts{}))
	return promhttp.HandlerFor(r, promhttp.HandlerOpts{})
}
