// Package metrics reads observed behaviour, from a Prometheus range API or a CSV
// of CloudWatch data points. Both end up under the CloudWatch metric names.
package metrics

import (
	"context"
	"encoding/csv"
	"encoding/json"
	"fmt"
	"io"
	"math"
	"net"
	"net/http"
	"net/url"
	"sort"
	"strconv"
	"strings"
	"time"
)

const (
	EngineCPU  = "EngineCPUUtilization"
	HostCPU    = "CPUUtilization"
	MemoryPct  = "DatabaseMemoryUsagePercentage"
	Freeable   = "FreeableMemory"
	Swap       = "SwapUsage"
	Evictions  = "Evictions"
	Conns      = "CurrConnections"
	ReplLag    = "ReplicationLag"
	ReadLat    = "SuccessfulReadRequestLatency"
	Throttling = "TrafficManagementActive"
)

var Known = []string{EngineCPU, HostCPU, MemoryPct, Freeable, Swap, Evictions, Conns, ReplLag, ReadLat, Throttling}

type Point struct {
	At    time.Time
	Value float64
}

type Series struct {
	Source string
	// Data is node -> metric -> points in time order.
	Data map[string]map[string][]Point
}

func (s *Series) add(node, metric string, p Point) {
	if s.Data[node] == nil {
		s.Data[node] = map[string][]Point{}
	}
	s.Data[node][metric] = append(s.Data[node][metric], p)
}

func (s *Series) Has(metric string) bool {
	for _, m := range s.Data {
		if len(m[metric]) > 0 {
			return true
		}
	}
	return false
}

// Match finds the rows of a node: by its address, its host, or the first label
// of its endpoint name, which is the CacheClusterId CloudWatch reports.
func (s *Series) Match(addr string) (string, bool) {
	host := addr
	if h, _, err := net.SplitHostPort(addr); err == nil {
		host = h
	}
	keys := []string{addr}
	if net.ParseIP(host) == nil {
		label, _, _ := strings.Cut(host, ".")
		keys = append(keys, host, label)
	}
	for _, k := range keys {
		if _, ok := s.Data[k]; ok {
			return k, true
		}
	}
	return "", false
}

// Peak is the highest one-minute mean of a node's metric.
type Peak struct {
	Value float64
	At    time.Time
	Span  time.Duration
	N     int
}

func (s *Series) Peak(node, metric string) Peak {
	pts := s.Data[node][metric]
	if len(pts) == 0 {
		return Peak{}
	}
	out := Peak{N: len(pts), At: pts[0].At, Span: pts[len(pts)-1].At.Sub(pts[0].At), Value: math.Inf(-1)}
	sum, from := 0.0, 0
	for i, p := range pts {
		sum += p.Value
		for p.At.Sub(pts[from].At) >= time.Minute {
			sum -= pts[from].Value
			from++
		}
		if mean := sum / float64(i-from+1); mean > out.Value {
			out.Value, out.At = mean, p.At
		}
	}
	return out
}

// Extreme is the highest, or lowest, single point of a node's metric.
func (s *Series) Extreme(node, metric string, highest bool) (v float64, ok bool) {
	for _, p := range s.Data[node][metric] {
		if !ok || highest == (p.Value > v) {
			v, ok = p.Value, true
		}
	}
	return
}

// End is the time of the newest point.
func (s *Series) End() (t time.Time) {
	for _, m := range s.Data {
		for _, pts := range m {
			if len(pts) > 0 && pts[len(pts)-1].At.After(t) {
				t = pts[len(pts)-1].At
			}
		}
	}
	return
}

// Recent is the mean and the maximum of a node's points in the last d of that series.
func (s *Series) Recent(node, metric string, d time.Duration) (mean, maxv float64, n int) {
	pts := s.Data[node][metric]
	if len(pts) == 0 {
		return
	}
	from := pts[len(pts)-1].At.Add(-d)
	var sum float64
	for _, p := range pts {
		if p.At.Before(from) {
			continue
		}
		if n == 0 || p.Value > maxv {
			maxv = p.Value
		}
		sum += p.Value
		n++
	}
	return sum / float64(n), maxv, n
}

func (s *Series) Nodes() []string {
	var out []string
	for n := range s.Data {
		out = append(out, n)
	}
	sort.Strings(out)
	return out
}

// ReadCSV takes timestamp,node,metric,value with a header row.
func ReadCSV(r io.Reader) (*Series, error) {
	c := csv.NewReader(r)
	c.TrimLeadingSpace = true
	head, err := c.Read()
	if err != nil {
		return nil, fmt.Errorf("csv: %w", err)
	}
	col := map[string]int{}
	for i, h := range head {
		col[strings.ToLower(strings.TrimSpace(h))] = i
	}
	for _, h := range []string{"timestamp", "node", "metric", "value"} {
		if _, ok := col[h]; !ok {
			return nil, fmt.Errorf("csv: header must be timestamp,node,metric,value (missing %q)", h)
		}
	}
	known := map[string]bool{}
	for _, k := range Known {
		known[k] = true
	}
	s := &Series{Source: "CSV file", Data: map[string]map[string][]Point{}}
	for line := 2; ; line++ {
		rec, err := c.Read()
		if err == io.EOF {
			break
		}
		if err != nil {
			return nil, fmt.Errorf("csv: %w", err)
		}
		m := rec[col["metric"]]
		if !known[m] {
			continue
		}
		at, err := time.Parse(time.RFC3339, rec[col["timestamp"]])
		if err != nil {
			return nil, fmt.Errorf("csv line %d: timestamp must be RFC 3339", line)
		}
		v, err := strconv.ParseFloat(rec[col["value"]], 64)
		if err != nil || math.IsNaN(v) || math.IsInf(v, 0) || v < 0 {
			return nil, fmt.Errorf("csv line %d: value is not a number of zero or more", line)
		}
		s.add(rec[col["node"]], m, Point{At: at, Value: v})
	}
	if len(s.Data) == 0 {
		return nil, fmt.Errorf("csv: no rows with a known metric (%s)", strings.Join(Known, ", "))
	}
	for _, m := range s.Data {
		for _, p := range m {
			sort.Slice(p, func(i, j int) bool { return p[i].At.Before(p[j].At) })
		}
	}
	return s, nil
}

// Queries are the redis_exporter expressions behind each metric.
var Queries = map[string]string{
	EngineCPU: `100 * (rate(redis_cpu_sys_main_thread_seconds_total[1m]) + rate(redis_cpu_user_main_thread_seconds_total[1m]))`,
	MemoryPct: `100 * redis_memory_used_bytes / (redis_memory_max_bytes > 0)`,
	Evictions: `rate(redis_evicted_keys_total[1m])`,
	Conns:     `redis_connected_clients`,
}

// Prometheus runs Queries over the last window. The node label is taken from
// "addr", then "instance", with a redis:// prefix removed.
func Prometheus(ctx context.Context, base string, window time.Duration) (*Series, error) {
	s := &Series{Source: "Prometheus range API", Data: map[string]map[string][]Point{}}
	end := time.Now()
	for metric, q := range Queries {
		v := url.Values{"query": {q}, "start": {strconv.FormatInt(end.Add(-window).Unix(), 10)},
			"end": {strconv.FormatInt(end.Unix(), 10)}, "step": {strconv.Itoa(max(5, int(window.Seconds())/10000+1))}}
		req, err := http.NewRequestWithContext(ctx, "GET", strings.TrimRight(base, "/")+"/api/v1/query_range?"+v.Encode(), nil)
		if err != nil {
			return nil, err
		}
		res, err := http.DefaultClient.Do(req)
		if err != nil {
			return nil, fmt.Errorf("prometheus: %w", err)
		}
		var body struct {
			Status string
			Error  string
			Data   struct {
				Result []struct {
					Metric map[string]string
					Values [][2]any
				}
			}
		}
		err = json.NewDecoder(io.LimitReader(res.Body, 16<<20)).Decode(&body)
		res.Body.Close()
		if err != nil || body.Status != "success" {
			return nil, fmt.Errorf("prometheus: query for %s: status %d %s", metric, res.StatusCode, body.Error)
		}
		for _, r := range body.Data.Result {
			node := r.Metric["addr"]
			if node == "" {
				node = r.Metric["instance"]
			}
			node = strings.TrimPrefix(strings.TrimPrefix(node, "rediss://"), "redis://")
			for _, p := range r.Values {
				ts, _ := p[0].(float64)
				str, _ := p[1].(string)
				f, err := strconv.ParseFloat(str, 64)
				if err != nil || f != f {
					continue
				}
				s.add(node, metric, Point{At: time.Unix(int64(ts), 0), Value: f})
			}
		}
	}
	if len(s.Data) == 0 {
		return nil, fmt.Errorf("prometheus at %s has no redis_exporter series in the last %s", base, window)
	}
	return s, nil
}
