package api

import (
	"encoding/json"
	"fmt"
	"math/rand"
	"net/http"
	"sort"
	"strconv"
	"sync"
	"time"

	"orderbook/internal/engine"
)

const (
	Market   = "ALP/USD"
	refPrice = 100
	maxBench = 50000
)

func seedGenesis() engine.Genesis {
	g := engine.Genesis{}
	for _, n := range []string{"alice", "bob", "carol", "dave", "maker"} {
		g[n] = engine.Account{Base: 10000, Quote: 1000000}
	}
	return g
}

type Server struct {
	mu      sync.Mutex
	eng     *engine.Engine
	genesis engine.Genesis
	mempool []engine.Tx
	blocks  []engine.Block
	hub     *hub
}

func New() *Server {
	s := &Server{hub: newHub()}
	s.reset()
	return s
}

func (s *Server) reset() {
	s.genesis = seedGenesis()
	s.mempool = nil
	s.seedBlocks()
}

func (s *Server) seedBlocks() {
	s.blocks = nil
	s.eng = engine.New(s.genesis, refPrice)
	seed := [][]engine.Tx{
		{
			{Type: engine.Place, Trader: "maker", Side: engine.Buy, Price: 98, Qty: 40},
			{Type: engine.Place, Trader: "maker", Side: engine.Sell, Price: 103, Qty: 40},
			{Type: engine.Place, Trader: "bob", Side: engine.Buy, Price: 99, Qty: 15},
			{Type: engine.Place, Trader: "carol", Side: engine.Sell, Price: 101, Qty: 25},
		},
		{
			{Type: engine.Place, Trader: "dave", Side: engine.Buy, Price: 102, Qty: 20},
			{Type: engine.Place, Trader: "alice", Side: engine.Sell, Price: 100, Qty: 12},
		},
	}
	for _, txs := range seed {
		s.blocks = append(s.blocks, s.eng.ExecuteBlock(txs))
	}
}

func (s *Server) Handler() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { writeJSON(w, 200, map[string]string{"status": "ok"}) })
	mux.HandleFunc("POST /v1/orders", s.submit)
	mux.HandleFunc("DELETE /v1/orders/{id}", s.cancel)
	mux.HandleFunc("GET /v1/markets/{base}/{quote}/orderbook", s.book)
	mux.HandleFunc("GET /v1/orderbook", s.book)
	mux.HandleFunc("GET /v1/mempool", s.pool)
	mux.HandleFunc("POST /v1/blocks", s.produce)
	mux.HandleFunc("GET /v1/blocks", s.listBlocks)
	mux.HandleFunc("GET /v1/blocks/{height}", s.getBlock)
	mux.HandleFunc("GET /v1/accounts", s.accounts)
	mux.HandleFunc("GET /v1/orders", s.myOrders)
	mux.HandleFunc("POST /v1/verify", s.verify)
	mux.HandleFunc("POST /v1/bench", s.bench)
	mux.HandleFunc("POST /v1/reset", s.doReset)
	mux.HandleFunc("GET /v1/stream", s.stream)
	return mux
}

func writeJSON(w http.ResponseWriter, code int, v any) {
	w.Header().Set("content-type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, code int, msg string) {
	writeJSON(w, code, map[string]string{"error": msg})
}

type orderReq struct {
	Trader string      `json:"trader"`
	Side   engine.Side `json:"side"`
	Price  int64       `json:"price"`
	Qty    int64       `json:"qty"`
}

func (s *Server) submit(w http.ResponseWriter, r *http.Request) {
	var req orderReq
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096)).Decode(&req); err != nil {
		fail(w, 400, "bad json")
		return
	}
	if req.Trader == "" || req.Price <= 0 || req.Qty <= 0 || (req.Side != engine.Buy && req.Side != engine.Sell) {
		fail(w, 400, "trader, side buy|sell, price > 0 and qty > 0 are required")
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	if len(s.mempool) >= 5000 {
		fail(w, 429, "mempool full")
		return
	}
	s.mempool = append(s.mempool, engine.Tx{Type: engine.Place, Trader: req.Trader, Side: req.Side, Price: req.Price, Qty: req.Qty})
	writeJSON(w, 202, map[string]any{"queued": true, "mempool": len(s.mempool), "executes_in_block": s.eng.Height() + 1})
}

func (s *Server) cancel(w http.ResponseWriter, r *http.Request) {
	id, err := strconv.ParseUint(r.PathValue("id"), 10, 64)
	trader := r.URL.Query().Get("trader")
	if err != nil || trader == "" {
		fail(w, 400, "numeric id and ?trader= are required")
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	s.mempool = append(s.mempool, engine.Tx{Type: engine.Cancel, Trader: trader, OrderID: id})
	writeJSON(w, 202, map[string]any{"queued": true, "mempool": len(s.mempool)})
}

func (s *Server) book(w http.ResponseWriter, _ *http.Request) {
	s.mu.Lock()
	defer s.mu.Unlock()
	writeJSON(w, 200, map[string]any{"market": Market, "book": s.eng.Book()})
}

func (s *Server) pool(w http.ResponseWriter, _ *http.Request) {
	s.mu.Lock()
	defer s.mu.Unlock()
	txs := s.mempool
	if txs == nil {
		txs = []engine.Tx{}
	}
	writeJSON(w, 200, map[string]any{"txs": txs})
}

func (s *Server) produceLocked() engine.Block {
	txs := s.mempool
	s.mempool = nil
	b := s.eng.ExecuteBlock(txs)
	s.blocks = append(s.blocks, b)
	if len(s.blocks) > 2000 {
		s.blocks = s.blocks[len(s.blocks)-2000:]
	}
	return b
}

func (s *Server) produce(w http.ResponseWriter, _ *http.Request) {
	s.mu.Lock()
	b := s.produceLocked()
	inv := s.eng.CheckInvariants()
	snap := s.snapshotLocked()
	s.mu.Unlock()
	s.hub.publish(snap)
	out := map[string]any{"block": b, "invariants_ok": inv == nil}
	if inv != nil {
		out["invariant_error"] = inv.Error()
	}
	writeJSON(w, 200, out)
}

func (s *Server) snapshotLocked() []byte {
	var last any
	if n := len(s.blocks); n > 0 {
		b := s.blocks[n-1]
		last = map[string]any{"height": b.Height, "hash": b.Hash, "txs": len(b.Txs), "trades": len(b.Trades), "clearing_price": b.ClearingPrice, "volume": b.Volume}
	}
	out, _ := json.Marshal(map[string]any{"type": "block", "block": last, "book": s.eng.Book(), "mempool": len(s.mempool)})
	return out
}

func (s *Server) snapshotJSON() []byte {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.snapshotLocked()
}

func (s *Server) listBlocks(w http.ResponseWriter, r *http.Request) {
	s.mu.Lock()
	defer s.mu.Unlock()
	type row struct {
		Height uint64 `json:"height"`
		Hash   string `json:"hash"`
		Txs    int    `json:"txs"`
		Trades int    `json:"trades"`
		Price  int64  `json:"clearing_price"`
		Volume int64  `json:"volume"`
	}
	n := 20
	if v, err := strconv.Atoi(r.URL.Query().Get("limit")); err == nil && v > 0 && v < 200 {
		n = v
	}
	rows := []row{}
	for i := len(s.blocks) - 1; i >= 0 && len(rows) < n; i-- {
		b := s.blocks[i]
		rows = append(rows, row{b.Height, b.Hash, len(b.Txs), len(b.Trades), b.ClearingPrice, b.Volume})
	}
	writeJSON(w, 200, map[string]any{"blocks": rows, "height": s.eng.Height()})
}

func (s *Server) getBlock(w http.ResponseWriter, r *http.Request) {
	h, err := strconv.ParseUint(r.PathValue("height"), 10, 64)
	if err != nil {
		fail(w, 400, "height must be a number")
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	for _, b := range s.blocks {
		if b.Height == h {
			writeJSON(w, 200, b)
			return
		}
	}
	fail(w, 404, "no such block")
}

func (s *Server) accounts(w http.ResponseWriter, _ *http.Request) {
	s.mu.Lock()
	defer s.mu.Unlock()
	writeJSON(w, 200, s.eng.Accounts())
}

func (s *Server) myOrders(w http.ResponseWriter, r *http.Request) {
	t := r.URL.Query().Get("trader")
	if t == "" {
		fail(w, 400, "?trader= is required")
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	writeJSON(w, 200, map[string]any{"orders": s.eng.Orders(t)})
}

// verify replays the whole retained log on a fresh engine, optionally after editing one
// block's tx the way a faulty or malicious node would.
func (s *Server) verify(w http.ResponseWriter, r *http.Request) {
	tamper := r.URL.Query().Get("tamper") == "1"
	s.mu.Lock()
	defer s.mu.Unlock()
	if len(s.blocks) == 0 || s.blocks[0].Height != 1 {
		fail(w, 409, "log was trimmed; reset to verify from genesis")
		return
	}
	log := append([]engine.Block{}, s.blocks...)
	edited := uint64(0)
	if tamper {
		for i := len(log) / 2; i < len(log); i++ {
			if len(log[i].Txs) > 0 && log[i].Txs[0].Qty > 0 {
				txs := append([]engine.Tx{}, log[i].Txs...)
				txs[0].Qty++
				log[i].Txs = txs
				edited = log[i].Height
				break
			}
		}
	}
	t0 := time.Now()
	bad, err := engine.Replay(s.genesis, refPrice, log)
	out := map[string]any{"blocks_replayed": len(log), "tampered_height": edited, "first_mismatch": bad, "ms": float64(time.Since(t0).Microseconds()) / 1000, "reproduced": bad == 0 && err == nil}
	if err != nil {
		out["invariant_error"] = err.Error()
	}
	writeJSON(w, 200, out)
}

func (s *Server) doReset(w http.ResponseWriter, _ *http.Request) {
	s.mu.Lock()
	s.genesis = seedGenesis()
	s.mempool = nil
	s.seedBlocks()
	snap := s.snapshotLocked()
	s.mu.Unlock()
	s.hub.publish(snap)
	writeJSON(w, 200, map[string]any{"reset": true})
}

var benchMu sync.Mutex

// bench runs a private engine so it cannot disturb the shared book.
func (s *Server) bench(w http.ResponseWriter, r *http.Request) {
	n := 20000
	if v, err := strconv.Atoi(r.URL.Query().Get("orders")); err == nil && v > 0 {
		n = min(v, maxBench)
	}
	if !benchMu.TryLock() {
		fail(w, 429, "a benchmark is already running")
		return
	}
	defer benchMu.Unlock()
	const perBlock = 500
	names := []string{"w", "x", "y", "z"}
	g := engine.Genesis{}
	for _, nm := range names {
		g[nm] = engine.Account{Base: 1_000_000_000, Quote: 1_000_000_000_000}
	}
	e := engine.New(g, refPrice)
	rng := rand.New(rand.NewSource(42))
	var blocks []engine.Block
	var durs []time.Duration
	trades := 0
	t0 := time.Now()
	for done := 0; done < n; done += perBlock {
		k := min(perBlock, n-done)
		txs := make([]engine.Tx, k)
		for i := range txs {
			side := engine.Buy
			if rng.Intn(2) == 0 {
				side = engine.Sell
			}
			txs[i] = engine.Tx{Type: engine.Place, Trader: names[rng.Intn(len(names))], Side: side, Price: int64(90 + rng.Intn(21)), Qty: int64(1 + rng.Intn(50))}
		}
		b0 := time.Now()
		b := e.ExecuteBlock(txs)
		durs = append(durs, time.Since(b0))
		trades += len(b.Trades)
		blocks = append(blocks, b)
	}
	el := time.Since(t0)
	sort.Slice(durs, func(i, j int) bool { return durs[i] < durs[j] })
	bad, err := engine.Replay(g, refPrice, blocks)
	inv := e.CheckInvariants()
	writeJSON(w, 200, map[string]any{
		"orders": n, "blocks": len(blocks), "trades": trades,
		"orders_per_sec": int(float64(n) / el.Seconds()),
		"block_p50_ms":   ms(durs[len(durs)/2]),
		"block_p99_ms":   ms(durs[min(len(durs)-1, len(durs)*99/100)]),
		"replay_matches": bad == 0 && err == nil,
		"invariants_ok":  inv == nil,
		"note":           fmt.Sprintf("%d orders in blocks of %d, seed 42, single core", n, perBlock),
	})
}

func ms(d time.Duration) float64 { return float64(d.Microseconds()) / 1000 }
