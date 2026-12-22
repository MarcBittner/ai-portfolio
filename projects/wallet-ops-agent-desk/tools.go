package main

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"math/big"
	"net/http"
	"regexp"
	"strings"
	"time"
)

type Tx struct {
	Hash     string  `json:"hash"`
	Chain    string  `json:"chain"`
	Status   string  `json:"status"`
	GasGwei  float64 `json:"gas_gwei,omitempty"`
	To       string  `json:"to,omitempty"`
	Note     string  `json:"note,omitempty"`
	DataFrom string  `json:"data_from"`
}

// Fictional records standing in for the internal explorer index.
var txIndex = map[string]Tx{
	"0xaaa1": {Hash: "0xaaa1", Chain: "Ethereum", Status: "pending", GasGwei: 0.004, Note: "nonce 41, submitted 6 hours ago"},
	"0xbbb2": {Hash: "0xbbb2", Chain: "Ethereum", Status: "reverted", GasGwei: 9, Note: "router revert: too little received"},
	"0xccc3": {Hash: "0xccc3", Chain: "BNB Smart Chain", Status: "success", GasGwei: 1, To: "0x1111111111111111111111111111111111111111", Note: "user expected it on Ethereum"},
	"0xddd4": {Hash: "0xddd4", Chain: "Ethereum", Status: "success", GasGwei: 8, To: "0xbad0000000000000000000000000000000000bad", Note: "approve(spender, unlimited) USDC"},
}

var flagged = map[string]string{"0xbad0000000000000000000000000000000000bad": "reported drainer contract (42 reports)"}

var fullHash = regexp.MustCompile(`^0x[0-9a-fA-F]{64}$`)

type Tools struct {
	RPC     string
	Timeout time.Duration
	Client  *http.Client
}

type Call struct {
	Tool     string         `json:"tool"`
	Args     map[string]any `json:"args"`
	Result   any            `json:"result,omitempty"`
	Error    string         `json:"error,omitempty"`
	Attempts int            `json:"attempts"`
	Millis   int64          `json:"ms"`
}

func (t *Tools) rpc(ctx context.Context, method string, params ...any) (json.RawMessage, error) {
	if params == nil {
		params = []any{}
	}
	body, _ := json.Marshal(map[string]any{"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, t.RPC, bytes.NewReader(body))
	if err != nil {
		return nil, err
	}
	req.Header.Set("content-type", "application/json")
	res, err := t.Client.Do(req)
	if err != nil {
		return nil, errors.New("node unreachable or timed out")
	}
	defer res.Body.Close()
	if res.StatusCode != 200 {
		return nil, fmt.Errorf("node answered HTTP %d", res.StatusCode)
	}
	var out struct {
		Result json.RawMessage `json:"result"`
		Error  *struct{ Message string }
	}
	if err := json.NewDecoder(res.Body).Decode(&out); err != nil {
		return nil, errors.New("node sent an unreadable reply")
	}
	if out.Error != nil {
		return nil, errors.New(out.Error.Message)
	}
	return out.Result, nil
}

func gwei(hex string) float64 {
	n, ok := new(big.Int).SetString(strings.TrimPrefix(hex, "0x"), 16)
	if !ok {
		return 0
	}
	f, _ := new(big.Float).Quo(new(big.Float).SetInt(n), big.NewFloat(1e9)).Float64()
	return f
}

// run gives every tool a deadline per attempt and one set of retries.
func run(ctx context.Context, timeout time.Duration, name string, args map[string]any, fn func(context.Context) (any, error)) Call {
	c := Call{Tool: name, Args: args}
	start := time.Now()
	for c.Attempts = 1; ; c.Attempts++ {
		actx, cancel := context.WithTimeout(ctx, timeout)
		res, err := fn(actx)
		cancel()
		if err == nil {
			c.Result, c.Error = res, ""
			break
		}
		c.Error = err.Error()
		if c.Attempts == 3 {
			break
		}
		time.Sleep(time.Duration(c.Attempts) * 150 * time.Millisecond)
	}
	c.Millis = time.Since(start).Milliseconds()
	return c
}

func (t *Tools) TxLookup(ctx context.Context, hash string, outage bool) Call {
	return run(ctx, t.Timeout, "tx_lookup", map[string]any{"hash": hash}, func(ctx context.Context) (any, error) {
		if outage {
			return nil, errors.New("explorer index returned HTTP 503 (simulated outage)")
		}
		if tx, ok := txIndex[hash]; ok {
			tx.DataFrom = "sample records"
			return tx, nil
		}
		if !fullHash.MatchString(hash) {
			return nil, errors.New("no such transaction")
		}
		raw, err := t.rpc(ctx, "eth_getTransactionByHash", hash)
		if err != nil {
			return nil, err
		}
		var r *struct{ To, GasPrice, BlockNumber string }
		if json.Unmarshal(raw, &r) != nil || r == nil {
			return nil, errors.New("no such transaction on Ethereum")
		}
		tx := Tx{Hash: hash, Chain: "Ethereum", Status: "pending", GasGwei: gwei(r.GasPrice), To: strings.ToLower(r.To), DataFrom: "live Ethereum node"}
		if r.BlockNumber != "" {
			rcpt, err := t.rpc(ctx, "eth_getTransactionReceipt", hash)
			if err != nil {
				return nil, err
			}
			var rc struct{ Status string }
			if json.Unmarshal(rcpt, &rc) != nil {
				return nil, errors.New("unreadable receipt")
			}
			if tx.Status = "success"; rc.Status == "0x0" {
				tx.Status = "reverted"
			}
		}
		return tx, nil
	})
}

type Gas struct {
	Gwei     float64 `json:"gwei"`
	DataFrom string  `json:"data_from"`
}

func (t *Tools) GasNow(ctx context.Context) Call {
	c := run(ctx, t.Timeout, "gas_price", map[string]any{"chain": "Ethereum"}, func(ctx context.Context) (any, error) {
		raw, err := t.rpc(ctx, "eth_gasPrice")
		if err != nil {
			return nil, err
		}
		var hex string
		if err := json.Unmarshal(raw, &hex); err != nil || gwei(hex) <= 0 {
			return nil, errors.New("node sent no price")
		}
		return Gas{gwei(hex), "live Ethereum node"}, nil
	})
	if c.Result == nil {
		c.Result = Gas{1, "last recorded value (node unavailable)"}
	}
	return c
}

func (t *Tools) Screen(ctx context.Context, addr string) Call {
	return run(ctx, t.Timeout, "address_screen", map[string]any{"address": addr}, func(context.Context) (any, error) {
		reason, bad := flagged[strings.ToLower(addr)]
		return map[string]any{"flagged": bad, "reason": reason}, nil
	})
}
