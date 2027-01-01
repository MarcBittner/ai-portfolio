// Command client-json is the reporting team: it reads JSON by key name, with no generated code.
package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"net/http"
	"time"

	"interfacechange/internal/team"
)

func main() {
	url := flag.String("url", "", "address of the connection as JSON")
	key := flag.String("key", "speedMbps", "the key this build reads")
	flag.Parse()
	r := team.Report{Reads: map[string]string{}, Calls: 1}
	client := http.Client{Timeout: 10 * time.Second}
	res, err := client.Get(*url)
	if err != nil {
		r.Error = err.Error()
		team.Print(r)
		return
	}
	defer res.Body.Close()
	body, err := io.ReadAll(io.LimitReader(res.Body, 4096))
	if err != nil || res.StatusCode != http.StatusOK {
		r.Error = fmt.Sprintf("HTTP %d", res.StatusCode)
		team.Print(r)
		return
	}
	r.Saw = "received " + string(body)
	if speed, err := read(body, *key); err != nil {
		r.Error = err.Error()
	} else {
		r.Reads["speed"] = speed
	}
	team.Print(r)
}

// read decodes into a typed record, as the team's own code does.
func read(body []byte, key string) (string, error) {
	switch key {
	case "bandwidthMbps":
		var v struct {
			Speed int32 `json:"bandwidthMbps"`
		}
		err := json.Unmarshal(body, &v)
		return fmt.Sprintf("speed %d Mbps", v.Speed), err
	case "speedText":
		var v struct {
			Speed string `json:"speedText"`
		}
		err := json.Unmarshal(body, &v)
		return "speed " + v.Speed, err
	default:
		var v struct {
			Speed int32 `json:"speedMbps"`
		}
		err := json.Unmarshal(body, &v)
		return fmt.Sprintf("speed %d Mbps", v.Speed), err
	}
}
