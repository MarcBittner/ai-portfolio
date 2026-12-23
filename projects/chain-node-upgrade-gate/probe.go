package main

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"strconv"
	"strings"
	"time"
)

var rpcClient = &http.Client{Timeout: 3 * time.Second}

func call(ctx context.Context, url, method string, out any, params ...any) error {
	if params == nil {
		params = []any{}
	}
	body, err := json.Marshal(map[string]any{"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
	if err != nil {
		return err
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, url, bytes.NewReader(body))
	if err != nil {
		return err
	}
	req.Header.Set("Content-Type", "application/json")
	resp, err := rpcClient.Do(req)
	if err != nil {
		return err
	}
	defer resp.Body.Close()
	var r struct {
		Result json.RawMessage `json:"result"`
		Error  *struct {
			Message string `json:"message"`
		} `json:"error"`
	}
	if err := json.NewDecoder(io.LimitReader(resp.Body, 1<<20)).Decode(&r); err != nil {
		return fmt.Errorf("%s: HTTP %d: %w", method, resp.StatusCode, err)
	}
	if r.Error != nil {
		return fmt.Errorf("%s: %s", method, r.Error.Message)
	}
	return json.Unmarshal(r.Result, out)
}

func quantity(ctx context.Context, url, method string) (int, error) {
	var s string
	if err := call(ctx, url, method, &s); err != nil {
		return 0, err
	}
	n, err := strconv.ParseInt(strings.TrimPrefix(s, "0x"), 16, 64)
	return int(n), err
}

func blockHash(ctx context.Context, url string, height int) (string, error) {
	var b struct {
		Hash string `json:"hash"`
	}
	err := call(ctx, url, "eth_getBlockByNumber", &b, fmt.Sprintf("0x%x", height), false)
	if err == nil && b.Hash == "" {
		err = fmt.Errorf("no block %d", height)
	}
	return b.Hash, err
}

// observe checks an Ethereum-compatible node against a trusted reference node.
func observe(ctx context.Context, node, reference string) (Observation, error) {
	var o Observation
	height, err := quantity(ctx, node, "eth_blockNumber")
	if err != nil {
		return o, err
	}
	o.HTTPUp = true
	var syncing any
	if err := call(ctx, node, "eth_syncing", &syncing); err != nil {
		return o, err
	}
	o.Syncing = syncing != false
	if o.Peers, err = quantity(ctx, node, "net_peerCount"); err != nil {
		return o, err
	}
	refHeight, err := quantity(ctx, reference, "eth_blockNumber")
	if err != nil {
		return o, fmt.Errorf("reference node: %w", err)
	}
	o.Behind = max(0, refHeight-height)
	// Compare a few blocks under the tip so a normal short reorg does not fail the node.
	at := max(0, min(height, refHeight)-2)
	mine, err := blockHash(ctx, node, at)
	if err != nil {
		return o, err
	}
	theirs, err := blockHash(ctx, reference, at)
	if err != nil {
		return o, fmt.Errorf("reference node: %w", err)
	}
	o.HashMatch = mine == theirs
	return o, nil
}

func flag01(b bool) int {
	if b {
		return 1
	}
	return 0
}

func metrics(o Observation) string {
	return fmt.Sprintf("chain_node_rpc_up %d\nchain_node_syncing %d\nchain_node_blocks_behind %d\nchain_node_peers %d\nchain_node_block_hash_match %d\n",
		flag01(o.HTTPUp), flag01(o.Syncing), o.Behind, o.Peers, flag01(o.HashMatch))
}
