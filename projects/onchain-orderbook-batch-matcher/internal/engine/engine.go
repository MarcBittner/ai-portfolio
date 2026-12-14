package engine

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"sort"
)

type Side string

const (
	Buy  Side = "buy"
	Sell Side = "sell"
)

const (
	Place  = "place"
	Cancel = "cancel"
)

type Tx struct {
	Type    string `json:"type"`
	Trader  string `json:"trader"`
	Side    Side   `json:"side,omitempty"`
	Price   int64  `json:"price,omitempty"`
	Qty     int64  `json:"qty,omitempty"`
	OrderID uint64 `json:"order_id,omitempty"`
}

type Result struct {
	OK      bool   `json:"ok"`
	Error   string `json:"error,omitempty"`
	OrderID uint64 `json:"order_id,omitempty"`
}

type Order struct {
	ID        uint64 `json:"id"`
	Trader    string `json:"trader"`
	Side      Side   `json:"side"`
	Price     int64  `json:"price"`
	Qty       int64  `json:"qty"`
	Remaining int64  `json:"remaining"`
}

type Trade struct {
	Buy    uint64 `json:"buy_order"`
	Sell   uint64 `json:"sell_order"`
	Buyer  string `json:"buyer"`
	Seller string `json:"seller"`
	Price  int64  `json:"price"`
	Qty    int64  `json:"qty"`
}

type Account struct {
	Base        int64 `json:"base"`
	Quote       int64 `json:"quote"`
	LockedBase  int64 `json:"locked_base"`
	LockedQuote int64 `json:"locked_quote"`
}

type Block struct {
	Height        uint64   `json:"height"`
	PrevHash      string   `json:"prev_hash"`
	Txs           []Tx     `json:"txs"`
	Results       []Result `json:"results"`
	Trades        []Trade  `json:"trades"`
	ClearingPrice int64    `json:"clearing_price"`
	Volume        int64    `json:"volume"`
	Hash          string   `json:"hash"`
}

type Genesis map[string]Account

type Engine struct {
	genesis   Genesis
	accounts  map[string]*Account
	orders    map[uint64]*Order
	nextID    uint64
	lastPrice int64
	height    uint64
	lastHash  string
}

func New(g Genesis, refPrice int64) *Engine {
	e := &Engine{genesis: g, accounts: map[string]*Account{}, orders: map[uint64]*Order{}, nextID: 1, lastPrice: refPrice}
	for k, v := range g {
		a := v
		e.accounts[k] = &a
	}
	e.lastHash = hex.EncodeToString(make([]byte, 32))
	return e
}

func (e *Engine) Height() uint64 { return e.height }

func (e *Engine) LastPrice() int64 { return e.lastPrice }

var ErrBadTx = errors.New("invalid tx")

func (e *Engine) apply(tx Tx) Result {
	switch tx.Type {
	case Place:
		return e.place(tx)
	case Cancel:
		return e.cancel(tx)
	}
	return Result{Error: "unknown tx type"}
}

func (e *Engine) place(tx Tx) Result {
	a, ok := e.accounts[tx.Trader]
	if !ok {
		return Result{Error: "unknown trader"}
	}
	if tx.Price <= 0 || tx.Qty <= 0 || (tx.Side != Buy && tx.Side != Sell) {
		return Result{Error: "price and qty must be positive, side buy or sell"}
	}
	switch tx.Side {
	case Buy:
		need := tx.Price * tx.Qty
		if a.Quote-a.LockedQuote < need {
			return Result{Error: "insufficient quote balance"}
		}
		a.LockedQuote += need
	case Sell:
		if a.Base-a.LockedBase < tx.Qty {
			return Result{Error: "insufficient base balance"}
		}
		a.LockedBase += tx.Qty
	}
	id := e.nextID
	e.nextID++
	e.orders[id] = &Order{ID: id, Trader: tx.Trader, Side: tx.Side, Price: tx.Price, Qty: tx.Qty, Remaining: tx.Qty}
	return Result{OK: true, OrderID: id}
}

func (e *Engine) release(o *Order) {
	a := e.accounts[o.Trader]
	if o.Side == Buy {
		a.LockedQuote -= o.Price * o.Remaining
	} else {
		a.LockedBase -= o.Remaining
	}
}

func (e *Engine) cancel(tx Tx) Result {
	o, ok := e.orders[tx.OrderID]
	if !ok {
		return Result{Error: "no such resting order"}
	}
	if o.Trader != tx.Trader {
		return Result{Error: "order belongs to another trader"}
	}
	e.release(o)
	delete(e.orders, o.ID)
	return Result{OK: true, OrderID: o.ID}
}

func (e *Engine) sides() (bids, asks []*Order) {
	for _, o := range e.orders {
		if o.Side == Buy {
			bids = append(bids, o)
		} else {
			asks = append(asks, o)
		}
	}
	sort.Slice(bids, func(i, j int) bool {
		if bids[i].Price != bids[j].Price {
			return bids[i].Price > bids[j].Price
		}
		return bids[i].ID < bids[j].ID
	})
	sort.Slice(asks, func(i, j int) bool {
		if asks[i].Price != asks[j].Price {
			return asks[i].Price < asks[j].Price
		}
		return asks[i].ID < asks[j].ID
	})
	return
}

// clearingPrice picks the price that maximises matched volume; ties go to the
// smallest order imbalance, then the price closest to the last trade, then the lowest price.
func clearingPrice(bids, asks []*Order, ref int64) (price, volume int64) {
	seen := map[int64]bool{}
	var cands []int64
	for _, o := range append(append([]*Order{}, bids...), asks...) {
		if !seen[o.Price] {
			seen[o.Price] = true
			cands = append(cands, o.Price)
		}
	}
	sort.Slice(cands, func(i, j int) bool { return cands[i] < cands[j] })
	var bestImb int64
	abs := func(x int64) int64 {
		if x < 0 {
			return -x
		}
		return x
	}
	for _, p := range cands {
		var d, s int64
		for _, b := range bids {
			if b.Price >= p {
				d += b.Remaining
			}
		}
		for _, a := range asks {
			if a.Price <= p {
				s += a.Remaining
			}
		}
		v := min(d, s)
		if v == 0 {
			continue
		}
		imb := abs(d - s)
		better := v > volume ||
			(v == volume && imb < bestImb) ||
			(v == volume && imb == bestImb && abs(p-ref) < abs(price-ref))
		if better {
			price, volume, bestImb = p, v, imb
		}
	}
	return
}

func (e *Engine) auction() (price, vol int64, trades []Trade) {
	bids, asks := e.sides()
	price, vol = clearingPrice(bids, asks, e.lastPrice)
	if vol == 0 {
		return 0, 0, nil
	}
	left := vol
	bi, ai := 0, 0
	for left > 0 {
		for bids[bi].Price < price || bids[bi].Remaining == 0 {
			bi++
		}
		for asks[ai].Price > price || asks[ai].Remaining == 0 {
			ai++
		}
		b, a := bids[bi], asks[ai]
		q := min(b.Remaining, a.Remaining, left)
		e.settle(b, a, price, q)
		trades = append(trades, Trade{Buy: b.ID, Sell: a.ID, Buyer: b.Trader, Seller: a.Trader, Price: price, Qty: q})
		left -= q
	}
	for id, o := range e.orders {
		if o.Remaining == 0 {
			delete(e.orders, id)
		}
	}
	e.lastPrice = price
	return price, vol, trades
}

func (e *Engine) settle(b, a *Order, price, q int64) {
	buyer, seller := e.accounts[b.Trader], e.accounts[a.Trader]
	buyer.LockedQuote -= b.Price * q
	buyer.Quote -= price * q
	buyer.Base += q
	seller.LockedBase -= q
	seller.Base -= q
	seller.Quote += price * q
	b.Remaining -= q
	a.Remaining -= q
}

func (e *Engine) snapshot() map[string]Account {
	m := make(map[string]Account, len(e.accounts))
	for k, v := range e.accounts {
		m[k] = *v
	}
	return m
}

func hashBlock(prev string, height uint64, txs []Tx, trades []Trade, accts map[string]Account) string {
	h := sha256.New()
	enc := json.NewEncoder(h)
	h.Write([]byte(prev))
	_ = enc.Encode(height)
	_ = enc.Encode(txs)
	_ = enc.Encode(trades)
	_ = enc.Encode(accts)
	return hex.EncodeToString(h.Sum(nil))
}

// ExecuteBlock runs the txs in order, then clears the book as one batch auction.
func (e *Engine) ExecuteBlock(txs []Tx) Block {
	e.height++
	b := Block{Height: e.height, PrevHash: e.lastHash, Txs: txs, Results: make([]Result, len(txs))}
	for i, tx := range txs {
		b.Results[i] = e.apply(tx)
	}
	b.ClearingPrice, b.Volume, b.Trades = e.auction()
	if b.Trades == nil {
		b.Trades = []Trade{}
	}
	b.Hash = hashBlock(b.PrevHash, b.Height, b.Txs, b.Trades, e.snapshot())
	e.lastHash = b.Hash
	return b
}

type Level struct {
	Price int64 `json:"price"`
	Qty   int64 `json:"qty"`
	Count int   `json:"orders"`
}

type Book struct {
	Bids      []Level `json:"bids"`
	Asks      []Level `json:"asks"`
	LastPrice int64   `json:"last_price"`
	Height    uint64  `json:"height"`
}

func (e *Engine) Book() Book {
	bids, asks := e.sides()
	return Book{Bids: levels(bids), Asks: levels(asks), LastPrice: e.lastPrice, Height: e.height}
}

func levels(os []*Order) []Level {
	out := []Level{}
	for _, o := range os {
		if n := len(out); n > 0 && out[n-1].Price == o.Price {
			out[n-1].Qty += o.Remaining
			out[n-1].Count++
			continue
		}
		out = append(out, Level{Price: o.Price, Qty: o.Remaining, Count: 1})
	}
	return out
}

func (e *Engine) Orders(trader string) []Order {
	out := []Order{}
	for _, o := range e.orders {
		if o.Trader == trader {
			out = append(out, *o)
		}
	}
	sort.Slice(out, func(i, j int) bool { return out[i].ID < out[j].ID })
	return out
}

func (e *Engine) Accounts() map[string]Account { return e.snapshot() }

// CheckInvariants returns the first violated invariant, or nil.
func (e *Engine) CheckInvariants() error {
	var base0, quote0, base, quote int64
	for _, a := range e.genesis {
		base0 += a.Base
		quote0 += a.Quote
	}
	lockedB, lockedQ := map[string]int64{}, map[string]int64{}
	for _, o := range e.orders {
		if o.Remaining <= 0 {
			return fmt.Errorf("order %d rests with remaining %d", o.ID, o.Remaining)
		}
		if o.Side == Buy {
			lockedQ[o.Trader] += o.Price * o.Remaining
		} else {
			lockedB[o.Trader] += o.Remaining
		}
	}
	for name, a := range e.accounts {
		base += a.Base
		quote += a.Quote
		if a.Base < 0 || a.Quote < 0 || a.LockedBase > a.Base || a.LockedQuote > a.Quote {
			return fmt.Errorf("account %s over-committed: %+v", name, *a)
		}
		if a.LockedBase != lockedB[name] || a.LockedQuote != lockedQ[name] {
			return fmt.Errorf("account %s locked funds do not match its resting orders", name)
		}
	}
	if base != base0 || quote != quote0 {
		return fmt.Errorf("supply changed: base %d->%d quote %d->%d", base0, base, quote0, quote)
	}
	bids, asks := e.sides()
	if len(bids) > 0 && len(asks) > 0 && bids[0].Price >= asks[0].Price {
		return fmt.Errorf("book crossed: best bid %d >= best ask %d", bids[0].Price, asks[0].Price)
	}
	return nil
}

// Replay re-executes the blocks' txs on a fresh engine and returns the first
// height whose hash differs from the recorded one, or 0 if the whole log reproduces.
func Replay(g Genesis, ref int64, blocks []Block) (firstBad uint64, err error) {
	e := New(g, ref)
	for _, b := range blocks {
		got := e.ExecuteBlock(b.Txs)
		if got.Hash != b.Hash {
			return b.Height, nil
		}
	}
	return 0, e.CheckInvariants()
}
