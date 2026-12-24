package control

import (
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"strconv"
	"time"
)

type prom struct {
	url    string
	client *http.Client
}

type sample struct {
	Labels map[string]string
	Value  float64
	At     time.Time
}

func (p *prom) get(ctx context.Context, path string, q url.Values, out any) error {
	ctx, cancel := context.WithTimeout(ctx, 4*time.Second)
	defer cancel()
	req, err := http.NewRequestWithContext(ctx, "GET", p.url+path+"?"+q.Encode(), nil)
	if err != nil {
		return err
	}
	res, err := p.client.Do(req)
	if err != nil {
		return err
	}
	defer res.Body.Close()
	var body struct {
		Status string          `json:"status"`
		Error  string          `json:"error"`
		Data   json.RawMessage `json:"data"`
	}
	if err := json.NewDecoder(io.LimitReader(res.Body, 8<<20)).Decode(&body); err != nil {
		return err
	}
	if body.Status != "success" {
		return fmt.Errorf("prometheus: %s", body.Error)
	}
	return json.Unmarshal(body.Data, out)
}

func point(p [2]any) (time.Time, float64) {
	sec, _ := p[0].(float64)
	text, _ := p[1].(string)
	v, _ := strconv.ParseFloat(text, 64)
	return time.UnixMilli(int64(sec * 1000)).UTC(), v
}

func (p *prom) query(ctx context.Context, q string) ([]sample, error) {
	var data struct {
		Result []struct {
			Metric map[string]string `json:"metric"`
			Value  [2]any            `json:"value"`
		} `json:"result"`
	}
	if err := p.get(ctx, "/api/v1/query", url.Values{"query": {q}}, &data); err != nil {
		return nil, err
	}
	out := make([]sample, len(data.Result))
	for i, r := range data.Result {
		at, v := point(r.Value)
		out[i] = sample{r.Metric, v, at}
	}
	return out, nil
}

type Point struct {
	At    time.Time `json:"at"`
	Value float64   `json:"value"`
}

func (p *prom) series(ctx context.Context, q string, back time.Duration) ([]Point, error) {
	now := time.Now()
	var data struct {
		Result []struct {
			Values [][2]any `json:"values"`
		} `json:"result"`
	}
	err := p.get(ctx, "/api/v1/query_range", url.Values{"query": {q}, "step": {"2"},
		"start": {strconv.FormatInt(now.Add(-back).Unix(), 10)}, "end": {strconv.FormatInt(now.Unix(), 10)}}, &data)
	out := []Point{}
	if err != nil || len(data.Result) == 0 {
		return out, err
	}
	for _, x := range data.Result[0].Values {
		at, v := point(x)
		out = append(out, Point{at, v})
	}
	return out, nil
}

type Alert struct {
	Name     string    `json:"name"`
	Sensor   string    `json:"sensor"`
	Customer string    `json:"customer"`
	State    string    `json:"state"`
	Since    time.Time `json:"since"`
	Summary  string    `json:"summary"`
}

func (p *prom) alerts(ctx context.Context) ([]Alert, error) {
	var data struct {
		Alerts []struct {
			Labels      map[string]string `json:"labels"`
			Annotations map[string]string `json:"annotations"`
			State       string            `json:"state"`
			ActiveAt    time.Time         `json:"activeAt"`
		} `json:"alerts"`
	}
	if err := p.get(ctx, "/api/v1/alerts", nil, &data); err != nil {
		return nil, err
	}
	out := []Alert{}
	for _, a := range data.Alerts {
		out = append(out, Alert{a.Labels["alertname"], a.Labels["sensor"], a.Labels["customer"], a.State, a.ActiveAt, a.Annotations["summary"]})
	}
	return out, nil
}
