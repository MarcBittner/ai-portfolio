// Package relay is a small, dependency-free model of cross-chain message
// delivery: a source chain with reorgs, a validator set that signs messages,
// a destination gateway that executes each message at most once, and a relayer
// that moves messages between them with retries.
package relay

import (
	"crypto/sha256"
	"encoding/hex"
	"fmt"
)

type Message struct {
	Src     string `json:"src"`
	Dst     string `json:"dst"`
	Nonce   uint64 `json:"nonce"`
	Sender  string `json:"sender"`
	Payload string `json:"payload"`
	Block   uint64 `json:"block"`
}

// ID binds every field except Block: a reorg may move a message to another
// block without changing what validators signed.
func (m Message) ID() string {
	h := sha256.Sum256([]byte(fmt.Sprintf("%s|%s|%d|%s|%s", m.Src, m.Dst, m.Nonce, m.Sender, m.Payload)))
	return hex.EncodeToString(h[:])
}

type Chain struct {
	Name   string
	Height uint64
	nonce  uint64
	events []Message
}

func NewChain(name string) *Chain { return &Chain{Name: name, Height: 10} }

func (c *Chain) Send(dst, sender, payload string) Message {
	c.nonce++
	m := Message{Src: c.Name, Dst: dst, Nonce: c.nonce, Sender: sender, Payload: payload, Block: c.Height}
	c.events = append(c.events, m)
	return m
}

func (c *Chain) Mine(n uint64) { c.Height += n }

// Reorg rewinds the head by depth blocks and drops every message included in them.
func (c *Chain) Reorg(depth uint64) (dropped []Message) {
	if depth >= c.Height {
		depth = c.Height - 1
	}
	c.Height -= depth
	kept := c.events[:0:0]
	for _, e := range c.events {
		if e.Block > c.Height {
			dropped = append(dropped, e)
			continue
		}
		kept = append(kept, e)
	}
	c.events = kept
	return dropped
}

func (c *Chain) Events() []Message { return append([]Message(nil), c.events...) }

// Confirmations counts the block holding the message as one.
func (c *Chain) Confirmations(m Message) uint64 {
	if c.Height < m.Block {
		return 0
	}
	return c.Height - m.Block + 1
}

func (c *Chain) Has(id string) bool {
	for _, e := range c.events {
		if e.ID() == id {
			return true
		}
	}
	return false
}
