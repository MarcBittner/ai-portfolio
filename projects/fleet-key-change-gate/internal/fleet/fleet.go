package fleet

import (
	"context"
	"crypto/tls"
	"crypto/x509"
	"encoding/json"
	"errors"
	"net/http"
	"os"
	"path/filepath"
	"time"

	"fleetgate/internal/roster"
	"fleetgate/internal/wire"
)

type Fleet struct {
	Sensors []*Sensor
	byName  map[string]*Sensor
}

// Open prepares all sensors. factory is the folder with one key file per sensor.
func Open(dir, factory, url, certFile string) (*Fleet, error) {
	pem, err := os.ReadFile(certFile)
	if err != nil {
		return nil, err
	}
	pool := x509.NewCertPool()
	if !pool.AppendCertsFromPEM(pem) {
		return nil, errors.New("no certificate in " + certFile)
	}
	f := &Fleet{byName: map[string]*Sensor{}}
	for _, r := range roster.All() {
		// Every sensor has its own connection, as real ones would.
		client := &http.Client{Transport: &http.Transport{TLSClientConfig: &tls.Config{RootCAs: pool, MinVersion: tls.VersionTLS12},
			MaxIdleConnsPerHost: 1, MaxConnsPerHost: 1, IdleConnTimeout: 45 * time.Second, WriteBufferSize: 2048, ReadBufferSize: 2048}}
		s, err := NewSensor(r, dir, filepath.Join(factory, r.Name+".json"), url, client)
		if err != nil {
			return nil, err
		}
		f.Sensors = append(f.Sensors, s)
		f.byName[r.Name] = s
	}
	return f, nil
}

func (f *Fleet) Run(ctx context.Context) {
	for _, s := range f.Sensors {
		go s.Run(ctx)
	}
}

// Handler is the second channel: what a phone call or a visit does in the real world.
func (f *Fleet) Handler() http.Handler {
	m := http.NewServeMux()
	m.HandleFunc("GET /state", func(w http.ResponseWriter, _ *http.Request) {
		out := make([]wire.SensorTruth, len(f.Sensors))
		for i, s := range f.Sensors {
			out[i] = s.Truth()
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(out)
	})
	m.HandleFunc("POST /code", func(w http.ResponseWriter, r *http.Request) {
		var in wire.Enrol
		if json.NewDecoder(http.MaxBytesReader(w, r.Body, 1024)).Decode(&in) != nil || f.byName[in.Sensor] == nil {
			http.Error(w, "no such sensor", 404)
			return
		}
		f.byName[in.Sensor].Code(in.Code)
		w.WriteHeader(204)
	})
	m.HandleFunc("POST /wake", func(w http.ResponseWriter, r *http.Request) {
		s := f.byName[r.FormValue("sensor")]
		if s == nil {
			http.Error(w, "no such sensor", 404)
			return
		}
		s.Wake()
		w.WriteHeader(204)
	})
	return m
}
