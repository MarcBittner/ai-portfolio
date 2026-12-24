package fleet

import (
	"encoding/json"
	"fmt"
	"math/rand/v2"
	"time"
)

var (
	sites   = []string{"mail.example", "files.example", "time.example", "pay.example", "video.example", "maps.example"}
	suites  = []string{"TLS_AES_128_GCM_SHA256", "TLS_AES_256_GCM_SHA384", "TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256"}
	letters = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"
)

// base holds the fields that every Zeek log starts with, and the running number this fleet adds.
type base struct {
	Path  string  `json:"_path"`
	Seq   int64   `json:"seq"`
	TS    float64 `json:"ts"`
	UID   string  `json:"uid"`
	OrigH string  `json:"id.orig_h"`
	OrigP int     `json:"id.orig_p"`
	RespH string  `json:"id.resp_h"`
	RespP int     `json:"id.resp_p"`
}

type connLog struct {
	base
	Proto     string  `json:"proto"`
	Service   string  `json:"service"`
	Duration  float64 `json:"duration"`
	OrigBytes int     `json:"orig_bytes"`
	RespBytes int     `json:"resp_bytes"`
	ConnState string  `json:"conn_state"`
}

type dnsLog struct {
	base
	Query string `json:"query"`
	QType string `json:"qtype_name"`
	RCode string `json:"rcode_name"`
}

type sslLog struct {
	base
	Version     string `json:"version"`
	Cipher      string `json:"cipher"`
	ServerName  string `json:"server_name"`
	Established bool   `json:"established"`
}

func uid() string {
	b := make([]byte, 17)
	for i := range b {
		b[i] = letters[rand.IntN(len(letters))]
	}
	return "C" + string(b)
}

// makeRecords writes a DNS lookup and the connection after it, sometimes with a TLS handshake.
func makeRecords(at time.Time, next func(string) int64) [][]byte {
	ts := func() float64 { return float64(at.UnixMicro()) / 1e6 }
	host := fmt.Sprintf("192.0.2.%d", 1+rand.IntN(250))
	site := sites[rand.IntN(len(sites))]
	b := func(stream, resp string, port int) base {
		return base{stream, next(stream), ts(), uid(), host, 32768 + rand.IntN(28000), resp, port}
	}
	server := fmt.Sprintf("198.51.100.%d", 1+rand.IntN(250))
	out := []any{
		dnsLog{b("dns", "192.0.2.53", 53), site, "A", "NOERROR"},
		connLog{b("conn", server, 443), "tcp", "ssl", rand.Float64() * 9, 400 + rand.IntN(9000), 900 + rand.IntN(90000), "SF"},
	}
	if rand.IntN(3) > 0 {
		out = append(out, sslLog{b("ssl", server, 443), "TLSv13", suites[rand.IntN(len(suites))], site, true})
	}
	lines := make([][]byte, len(out))
	for i := range out {
		lines[i], _ = json.Marshal(out[i])
	}
	return lines
}
